"""The public forms are laid out in blocks (UI redesign, PR 16): no field may get lost."""

from apps.addressbook.forms import PromoterPublicForm
from apps.roadmaps.forms import TourRequestForm


def _names(fields):
    return [field.name for field in fields]


def _laid_out(form):
    return [name for block in form.sections if block["title"] for name in _names(block["fields"])]


def test_every_organiser_field_is_in_a_block_or_in_a_contact():
    form = PromoterPublicForm()
    contacts = [name for contact in form.contacts for name in _names(contact)]

    assert sorted(_laid_out(form) + contacts) == sorted(form.fields)


def test_every_tour_field_is_in_a_titled_block():
    form = TourRequestForm()

    assert sorted(_laid_out(form)) == sorted(form.fields)
