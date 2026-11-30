from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.challenges.models import Challenge
from .forms import AuthorityResponseForm
from .models import Authority, AuthorityRepresentative


@login_required
@require_POST
def submit_authority_response_view(request, challenge_slug, authority_id):
    challenge = get_object_or_404(
        Challenge, slug=challenge_slug, is_public=True
    )
    authority = get_object_or_404(
        Authority,
        id=authority_id,
        verification_status=Authority.VerificationStatus.VERIFIED,
        verified_by__isnull=False,
        verified_at__isnull=False,
    )
    representative = get_object_or_404(
        AuthorityRepresentative.objects.select_related("authority"),
        authority=authority,
        user=request.user,
        is_active=True,
        verified_by__isnull=False,
        verified_at__isnull=False,
    )
    form = AuthorityResponseForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Add a response with valid details and try again.")
        return redirect("challenges:challenge_detail", slug=challenge.slug)
    response = form.save(commit=False)
    response.challenge = challenge
    response.authority = authority
    response.representative = representative
    response.save()
    messages.success(request, "Official response published to the challenge record.")
    return redirect("challenges:challenge_detail", slug=challenge.slug)
