"""The page a contract's recipient reaches from the link in the e-mail (CTR-08). No account.

The secret token gives access to one PDF (the version that was sent) and to nothing else.
"""

from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.clickjacking import xframe_options_sameorigin

from apps.core.services import get_client_ip
from apps.core.views import protect_secret_page

from . import services, signature
from .models import SignatureEvent


class PublicContractDownloadView(View):
    def get(self, request, token):
        link = services.find_share_link(token)
        if link is None:
            raise Http404  # an unknown token gets the same answer as any unknown page
        if not link.is_active:
            response = render(
                request, "public/contract_link_closed.html", {"tenant": link.tenant}, status=410
            )
            return protect_secret_page(response)
        version = link.version
        response = FileResponse(
            version.pdf_file.open("rb"),
            content_type="application/pdf",
            as_attachment=True,
            filename=f"{link.contract.reference or 'contrat'}-v{version.number}.pdf",
        )
        return protect_secret_page(response)


class SignatureLinkMixin:
    """Every signature view: the token finds one open request, otherwise it is a 404."""

    def dispatch(self, request, token, *args, **kwargs):
        self.sig_request = signature.get_request_by_token(token)
        if self.sig_request is None:
            raise Http404
        self.token = token
        return super().dispatch(request, token, *args, **kwargs)

    def page(self, request, template, status=200, **context):
        context.update(sig_request=self.sig_request, token=self.token)
        context.setdefault("gig", self.sig_request.contract.gig)
        response = render(request, template, context, status=status)
        # The page holds a form: "same-origin" keeps the CSRF check working (see the helper).
        return protect_secret_page(response, referrer="same-origin")

    def form_step(self, request, step, error="", status=200):
        post = request.POST
        return self.page(
            request,
            "documents/signature/_form.html",
            status=status,
            step=step,
            error=error,
            name=post.get("name", self.sig_request.signer_name_expected),
            capacity=post.get("capacity", ""),
            accepted=bool(post.get("accept")),
            masked_email=_mask(self.sig_request.signer_email),
        )


class PublicSignatureView(SignatureLinkMixin, View):
    def get(self, request, token):
        sig_request = self.sig_request
        if (
            sig_request.status == sig_request.Status.PENDING
            and not sig_request.events.filter(kind=SignatureEvent.Kind.OPENED).exists()
        ):
            signature.log_event(
                sig_request, SignatureEvent.Kind.OPENED, get_client_ip(request), _agent(request)
            )
        step = "done" if sig_request.status == sig_request.Status.SIGNED else "start"
        return self.page(
            request,
            "documents/signature/page.html",
            step=step,
            name=sig_request.signer_name_expected,
            capacity="",
            accepted=False,
        )


class PublicSignaturePdfView(SignatureLinkMixin, View):
    @method_decorator(xframe_options_sameorigin)  # shown in an <iframe> of the signing page
    def get(self, request, token):
        version = self.sig_request.version
        response = FileResponse(
            version.pdf_file.open("rb"),
            content_type="application/pdf",
            filename=f"{self.sig_request.contract.reference or 'contrat'}-v{version.number}.pdf",
        )
        return protect_secret_page(response)


class PublicSignatureCertificateView(SignatureLinkMixin, View):
    def get(self, request, token):
        if not self.sig_request.certificate_file:
            raise Http404
        response = FileResponse(
            self.sig_request.certificate_file.open("rb"),
            content_type="application/pdf",
            as_attachment=True,
            filename=f"certificat-{self.sig_request.contract.reference or 'contrat'}.pdf",
        )
        return protect_secret_page(response)


def _mask(email):
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def _agent(request):
    return request.META.get("HTTP_USER_AGENT", "")[:500]


class PublicSignatureCodeView(SignatureLinkMixin, View):
    def post(self, request, token):
        if not request.POST.get("name", "").strip() or not request.POST.get("accept"):
            return self.form_step(
                request, "start", "Saisissez votre nom et cochez « Bon pour accord »."
            )
        if signature.too_many_code_posts(self.sig_request):
            return protect_secret_page(HttpResponse("Trop de tentatives.", status=429))
        try:
            signature.send_otp(self.sig_request, get_client_ip(request), _agent(request))
        except signature.SignatureError as error:
            return self.form_step(request, "start", str(error))
        return self.form_step(request, "code")


class PublicSignatureSignView(SignatureLinkMixin, View):
    def post(self, request, token):
        if signature.too_many_code_posts(self.sig_request):
            return protect_secret_page(HttpResponse("Trop de tentatives.", status=429))
        post = request.POST
        try:
            self.sig_request = signature.sign(
                self.sig_request,
                post.get("code", ""),
                post.get("name", ""),
                post.get("capacity", ""),
                bool(post.get("accept")),
                get_client_ip(request),
                _agent(request),
            )
        except signature.SignatureError as error:
            return self.form_step(request, "code", str(error))
        return self.form_step(request, "done")
