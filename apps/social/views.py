from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Count
from django.core.paginator import Paginator
from django.http import Http404
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from datetime import timedelta
from django.views.decorators.http import require_POST
from .models import (
    Community,
    CommunityMembership,
    Post,
    PostComment,
    PostMedia,
    PostReaction,
    PostBookmark,
)
from apps.accounts.models import Notification
from apps.moderation.models import AuditEvent
from apps.taxonomy.models import Category
from apps.geography.models import Locality
from apps.reports.models import ProblemReport, PUBLIC_REPORT_STATUSES
from apps.reports.services import sanitize_report_image, submit_report
from apps.challenges.models import Challenge


def _safe_redirect_back(request, fallback="public:feed"):
    referer = request.META.get("HTTP_REFERER", "")
    if referer and url_has_allowed_host_and_scheme(
        referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(referer)
    return redirect(fallback)


def communities_list_view(request):
    """Discover geographic and interest-based civic communities."""
    query = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "")
    locality_id = request.GET.get("locality", "")

    communities = (
        Community.objects.filter(is_active=True)
        .select_related("category", "locality", "created_by")
        .annotate(
            num_members=Count(
                "memberships",
                filter=Q(memberships__status=CommunityMembership.Status.ACTIVE),
                distinct=True,
            ),
            num_posts=Count("posts", distinct=True),
        )
        .order_by("name", "id")
    )

    if query:
        communities = communities.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category_slug:
        communities = communities.filter(category__slug=category_slug)
    if locality_id:
        communities = communities.filter(locality_id=locality_id)
    communities = Paginator(communities, 9).get_page(request.GET.get("page"))

    joined_ids = set()
    if request.user.is_authenticated:
        joined_ids = set(
            CommunityMembership.objects.filter(
                user=request.user,
                status=CommunityMembership.Status.ACTIVE,
            ).values_list("community_id", flat=True)
        )

    context = {
        "communities": communities,
        "joined_ids": joined_ids,
        "categories": Category.objects.filter(is_active=True),
        "localities": Locality.objects.filter(is_active=True),
        "query": query,
        "selected_category": category_slug,
        "selected_locality": locality_id,
    }
    return render(request, "social/communities_list.html", context)


def community_detail_view(request, slug):
    """Dedicated community hub with posts, active challenges, and members."""
    community = get_object_or_404(Community.objects.select_related("category", "locality", "created_by"), slug=slug)
    is_owner = request.user.is_authenticated and community.created_by_id == request.user.id
    if not community.is_active and not (is_owner or getattr(request.user, "is_staff", False) or getattr(request.user, "is_moderator", False)):
        raise Http404
    is_member = False
    if request.user.is_authenticated:
        is_member = CommunityMembership.objects.filter(
            community=community, user=request.user, status=CommunityMembership.Status.ACTIVE
        ).exists()
    posts_qs = (
        community.posts.select_related("author", "category", "locality", "escalated_report")
        .prefetch_related("likes", "comments__author")
        .order_by("-created_at")
    )
    if not (is_member or is_owner or getattr(request.user, "is_platform_moderator", False)):
        posts_qs = posts_qs.filter(visibility=Post.Visibility.PUBLIC)
    posts = Paginator(posts_qs, 10).get_page(request.GET.get("page"))
    memberships = Paginator(
        community.memberships.filter(status=CommunityMembership.Status.ACTIVE)
        .select_related("user", "user__profile")
        .prefetch_related("user__profile__skills"),
        24,
    ).get_page(request.GET.get("members_page"))
    can_delete = not community.posts.exists() and community.memberships.filter(status=CommunityMembership.Status.ACTIVE).count() <= 1

    related_challenges = Challenge.objects.filter(is_public=True).exclude(stage=Challenge.Stage.DRAFT)
    if community.category:
        related_challenges = related_challenges.filter(category=community.category)
    elif community.locality:
        related_challenges = related_challenges.filter(locality=community.locality)
    related_challenges = related_challenges.select_related("category", "locality")[:5]

    return render(request, "social/community_detail.html", {
        "community": community,
        "posts": posts,
        "memberships": memberships,
        "is_member": is_member,
        "is_owner": is_owner,
        "can_delete": can_delete,
        "related_challenges": related_challenges,
    })


@login_required
@require_POST
def manage_community_view(request, slug):
    community = get_object_or_404(Community, slug=slug)
    if community.created_by_id != request.user.id and not request.user.is_staff:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Only the creator can manage this community.")
    action = request.POST.get("action")
    if action in {"close", "reopen"}:
        community.is_active = action == "reopen"
        community.status = Community.Status.ACTIVE if action == "reopen" else Community.Status.CLOSED
        community.save(update_fields=["is_active", "status"])
        AuditEvent.objects.create(
            actor=request.user,
            action=f"social.community.{action}",
            target_type="Community",
            target_id=str(community.id),
        )
        messages.success(request, "Community closed." if action == "close" else "Community reopened.")
    elif action == "remove_member":
        target_id = request.POST.get("user_id")
        reason = (request.POST.get("removal_reason") or "Removed by community administrator").strip()[:300]
        membership = CommunityMembership.objects.filter(
            community=community,
            user_id=target_id,
            status=CommunityMembership.Status.ACTIVE,
        ).select_related("user").first()
        if not membership or membership.user_id == community.created_by_id:
            messages.error(request, "Cannot remove this member.")
        else:
            membership.status = CommunityMembership.Status.REMOVED
            membership.removed_by = request.user
            membership.removal_reason = reason
            membership.removed_at = timezone.now()
            membership.save(update_fields=["status", "removed_by", "removal_reason", "removed_at"])
            AuditEvent.objects.create(
                actor=request.user,
                action="social.community.member_removed",
                target_type="CommunityMembership",
                target_id=str(membership.id),
                previous_data={"status": "active", "user": membership.user.email},
                new_data={"status": "removed", "reason": reason},
            )
            Notification.notify(
                recipient=membership.user,
                actor=request.user,
                verb=f"removed you from community '{community.name}' ({reason})",
                category=Notification.Category.SOCIAL,
                target_url="/social/communities/",
            )
            messages.success(request, f"Removed {membership.user.get_public_name()} from {community.name}.")
    elif action == "delete":
        has_content = community.posts.exists() or community.memberships.exclude(user=request.user).exists()
        if has_content:
            messages.error(request, "This community has posts or members. Close it instead so its civic history stays available.")
        else:
            community.delete()
            messages.success(request, "Community deleted.")
            return redirect("social:communities_list")
    return redirect("social:community_detail", slug=community.slug)


@login_required
@require_POST
def toggle_community_membership_htmx(request, slug):
    community = get_object_or_404(Community, slug=slug, is_active=True)
    membership = CommunityMembership.objects.filter(community=community, user=request.user).first()
    if membership and membership.status == CommunityMembership.Status.REMOVED:
        messages.error(request, "You were removed from this community by its administrator.")
        return render(request, "social/partials/community_join_btn.html", {
            "community": community,
            "is_member": False,
        })
    if membership:
        membership.delete()
        is_member = False
    else:
        CommunityMembership.objects.create(community=community, user=request.user)
        is_member = True
        Notification.notify(
            recipient=community.created_by,
            actor=request.user,
            verb=f"joined your community {community.name}",
            category=Notification.Category.SOCIAL,
            target_url=f"/social/communities/{community.slug}/",
        )

    return render(request, "social/partials/community_join_btn.html", {
        "community": community,
        "is_member": is_member,
    })


@login_required
def create_community_view(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        description = request.POST.get("description", "").strip()
        category_id = request.POST.get("category_id") or None
        locality_id = request.POST.get("locality_id") or None

        if not name or not description:
            messages.error(request, "Community name and purpose description are required.")
            return redirect("social:communities_list")

        if Community.objects.filter(name__iexact=name).exists():
            messages.error(request, "A community with this name already exists.")
            return redirect("social:communities_list")

        category = Category.objects.filter(id=category_id, is_active=True).first() if category_id and str(category_id).isdecimal() else None
        locality = Locality.objects.filter(id=locality_id, is_active=True).first() if locality_id and str(locality_id).isdecimal() else None

        community = Community.objects.create(
            name=name[:140],
            description=description[:600],
            category=category,
            locality=locality,
            created_by=request.user,
        )
        CommunityMembership.objects.create(
            community=community,
            user=request.user,
            role=CommunityMembership.Role.ADMIN,
        )
        messages.success(request, f"Community '{community.name}' created.")
        return redirect("social:community_detail", slug=community.slug)

    return redirect("social:communities_list")


@login_required
@require_POST
def create_post_view(request):
    """Create a general community post (observation, knowledge, discussion, activity, etc.)."""
    content = request.POST.get("content", "").strip()
    title = request.POST.get("title", "").strip()[:200]
    post_type = request.POST.get("post_type", Post.PostType.OBSERVATION)
    category_id = request.POST.get("category_id") or None
    locality_id = request.POST.get("locality_id") or None
    community_id = request.POST.get("community_id") or None
    lat_raw = request.POST.get("latitude", "").strip()
    lng_raw = request.POST.get("longitude", "").strip()
    image_file = request.FILES.get("image")

    if post_type not in dict(Post.PostType.choices):
        post_type = Post.PostType.OBSERVATION

    if not content:
        messages.error(request, "Post content cannot be empty.")
        return _safe_redirect_back(request)

    if len(content) > 2500:
        messages.error(request, "Post content must be 2,500 characters or fewer.")
        return _safe_redirect_back(request)

    category = None
    if category_id:
        if not str(category_id).isdecimal():
            messages.error(request, "Invalid category selected.")
            return _safe_redirect_back(request)
        category = Category.objects.filter(id=category_id, is_active=True).first()
        if not category:
            messages.error(request, "Selected category is unavailable.")
            return _safe_redirect_back(request)

    locality = None
    if locality_id:
        if not str(locality_id).isdecimal():
            messages.error(request, "Invalid locality selected.")
            return _safe_redirect_back(request)
        locality = Locality.objects.filter(id=locality_id, is_active=True).first()
        if not locality:
            messages.error(request, "Selected locality is unavailable.")
            return _safe_redirect_back(request)

    community = None
    if community_id:
        if not str(community_id).isdecimal():
            messages.error(request, "Invalid community selected.")
            return _safe_redirect_back(request)
        community = Community.objects.filter(id=community_id, is_active=True).first()
        if not community:
            messages.error(request, "That community is closed or unavailable, so it cannot accept new posts.")
            return _safe_redirect_back(request)

    latitude = None
    longitude = None
    if lat_raw or lng_raw:
        if not (lat_raw and lng_raw):
            messages.error(request, "Provide both map coordinates or leave the map pin unset.")
            return _safe_redirect_back(request)
        try:
            latitude = float(lat_raw)
            longitude = float(lng_raw)
        except ValueError:
            messages.error(request, "Map pin coordinates are invalid.")
            return _safe_redirect_back(request)
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            messages.error(request, "Map pin coordinates are outside the valid range.")
            return _safe_redirect_back(request)

    sanitized_image = None
    if image_file:
        if image_file.size > 5 * 1024 * 1024:
            messages.error(request, "Choose an image smaller than 5 MB.")
            return _safe_redirect_back(request)
        try:
            sanitized_image = sanitize_report_image(image_file)
        except ValueError as error:
            messages.error(request, str(error))
            return _safe_redirect_back(request)

    post = Post.objects.create(
        author=request.user,
        post_type=post_type,
        title=title,
        content=content,
        image=sanitized_image,
        category=category,
        locality=locality,
        community=community,
        latitude=latitude,
        longitude=longitude,
        has_map_pin=latitude is not None and longitude is not None,
    )
    for extra_file in request.FILES.getlist("media_files"):
        if extra_file.size <= 5 * 1024 * 1024:
            try:
                clean_extra = sanitize_report_image(extra_file)
                PostMedia.objects.create(post=post, file=clean_extra, media_type=PostMedia.MediaType.IMAGE)
            except ValueError:
                pass

    if request.headers.get("HX-Request") and not request.headers.get("HX-Boosted"):
        return render(request, "public/partials/feed_post_card.html", {
            "item": post,
            "is_just_posted": True,
        })

    messages.success(request, "Post shared with the community.")
    return _safe_redirect_back(request)


@login_required
@require_POST
def delete_own_post_view(request, ref):
    post = get_object_or_404(Post, public_reference=ref, author=request.user)
    if post.created_at < timezone.now() - timedelta(hours=24):
        messages.error(request, "Posts can only be deleted during the first 24 hours.")
    elif post.escalated_report_id:
        messages.error(request, "This post is linked to a formal report and can no longer be deleted.")
    else:
        community = post.community
        if post.image:
            post.image.delete(save=False)
        post.delete()
        messages.success(request, "Your post was deleted.")
        if community:
            return redirect("social:community_detail", slug=community.slug)
    return redirect("public:feed")


@login_required
@require_POST
def toggle_post_like_htmx(request, ref):
    post = get_object_or_404(Post.objects.select_related("community"), public_reference=ref)
    if not _can_access_post(request.user, post):
        raise Http404
    reaction_type = request.POST.get("reaction_type", PostReaction.ReactionType.LIKE)
    if reaction_type not in dict(PostReaction.ReactionType.choices):
        reaction_type = PostReaction.ReactionType.LIKE
    if post.likes.filter(id=request.user.id).exists():
        post.likes.remove(request.user)
        PostReaction.objects.filter(post=post, user=request.user).delete()
        is_liked = False
    else:
        post.likes.add(request.user)
        PostReaction.objects.update_or_create(
            post=post,
            user=request.user,
            defaults={"reaction_type": reaction_type},
        )
        is_liked = True
        Notification.notify(
            recipient=post.author,
            actor=request.user,
            verb="appreciated your community post",
            category=Notification.Category.SOCIAL,
            target_url="/feed/",
        )

    return render(request, "social/partials/post_like_btn.html", {
        "post": post,
        "is_liked": is_liked,
        "count": post.likes.count(),
    })


def _can_access_post(user, post):
    if post.community_id and not post.community.is_active:
        return user.is_authenticated and (
            post.community.created_by_id == user.id or getattr(user, "is_platform_moderator", False)
        )
    if post.visibility == Post.Visibility.COMMUNITY_ONLY and post.community_id:
        if not user.is_authenticated:
            return False
        if getattr(user, "is_platform_moderator", False) or post.author_id == user.id:
            return True
        return CommunityMembership.objects.filter(
            community_id=post.community_id,
            user=user,
            status=CommunityMembership.Status.ACTIVE,
        ).exists()
    return True


@login_required
@require_POST
def toggle_bookmark_view(request):
    post_ref = request.POST.get("post_ref", "").strip()
    challenge_slug = request.POST.get("challenge_slug", "").strip()
    report_ref = request.POST.get("report_ref", "").strip()

    if post_ref:
        post = get_object_or_404(Post.objects.select_related("community"), public_reference=post_ref)
        if not _can_access_post(request.user, post):
            raise Http404
        bm = PostBookmark.objects.filter(user=request.user, post=post).first()
        if bm:
            bm.delete()
            messages.info(request, "Removed post from bookmarks.")
        else:
            PostBookmark.objects.create(user=request.user, post=post)
            messages.success(request, "Saved post to your bookmarks.")
    elif challenge_slug:
        challenge = get_object_or_404(Challenge, slug=challenge_slug)
        if (not challenge.is_public or challenge.stage == Challenge.Stage.DRAFT) and not (
            challenge.steward_id == request.user.id or getattr(request.user, "is_platform_moderator", False)
        ):
            raise Http404
        bm = PostBookmark.objects.filter(user=request.user, challenge=challenge).first()
        if bm:
            bm.delete()
            messages.info(request, "Removed challenge from bookmarks.")
        else:
            PostBookmark.objects.create(user=request.user, challenge=challenge)
            messages.success(request, "Saved challenge to your bookmarks.")
    elif report_ref:
        report = get_object_or_404(ProblemReport, public_reference=report_ref)
        can_view = (
            report.submitted_by_id == request.user.id
            or getattr(request.user, "is_platform_moderator", False)
            or report.status in PUBLIC_REPORT_STATUSES
        )
        if not can_view:
            raise Http404
        bm = PostBookmark.objects.filter(user=request.user, problem_report=report).first()
        if bm:
            bm.delete()
            messages.info(request, "Removed report from bookmarks.")
        else:
            PostBookmark.objects.create(user=request.user, problem_report=report)
            messages.success(request, "Saved report to your bookmarks.")

    return _safe_redirect_back(request, fallback="social:bookmarks")


@login_required
def bookmarks_list_view(request):
    raw_bookmarks = list(
        request.user.bookmarks.select_related(
            "post",
            "post__author",
            "post__community",
            "challenge",
            "problem_report",
        ).order_by("-created_at")
    )
    visible_bookmarks = []
    for bm in raw_bookmarks:
        if bm.post_id and not _can_access_post(request.user, bm.post):
            continue
        if bm.challenge_id and (not bm.challenge.is_public or bm.challenge.stage == Challenge.Stage.DRAFT) and not (
            bm.challenge.steward_id == request.user.id or getattr(request.user, "is_platform_moderator", False)
        ):
            continue
        if bm.problem_report_id and bm.problem_report.status not in PUBLIC_REPORT_STATUSES and not (
            bm.problem_report.submitted_by_id == request.user.id or getattr(request.user, "is_platform_moderator", False)
        ):
            continue
        visible_bookmarks.append(bm)
    return render(request, "social/bookmarks.html", {"bookmarks": visible_bookmarks})


@login_required
@require_POST
def add_post_comment_htmx(request, ref):
    post = get_object_or_404(Post.objects.select_related("community"), public_reference=ref)
    if not _can_access_post(request.user, post):
        raise Http404
    content = request.POST.get("content", "").strip()
    parent_id = request.POST.get("parent_id") or None

    if not content:
        return render(request, "collaboration/partials/comment_error.html", {"error": "Comment cannot be empty."})

    parent_comment = None
    if parent_id:
        parent_comment = PostComment.objects.filter(id=parent_id, post=post).first()

    comment = PostComment.objects.create(
        post=post,
        parent=parent_comment,
        author=request.user,
        content=content,
    )

    Notification.notify(
        recipient=post.author,
        actor=request.user,
        verb=f"commented on your {post.get_post_type_display().lower()} post",
        category=Notification.Category.SOCIAL,
        target_url="/feed/",
    )

    return render(request, "social/partials/post_comment_item.html", {
        "comment": comment,
        "post": post,
    })


@login_required
@require_POST
def escalate_post_to_report_view(request, ref):
    """
    Bridge from social Post to structured civic ProblemReport + ModerationCase.
    """
    post = get_object_or_404(Post, public_reference=ref)

    if post.author_id != request.user.id and not (request.user.is_staff or request.user.is_moderator):
        from django.http import Http404
        raise Http404

    if post.escalated_report:
        messages.info(request, "This post has already been escalated to a formal Problem Report.")
        return redirect("reports:report_tracking", ref=post.escalated_report.public_reference)

    fallback_cat = post.category or Category.objects.filter(is_active=True).first()
    fallback_loc = post.locality or getattr(request.user.profile, "locality", None) or Locality.objects.filter(is_active=True).first()

    if not fallback_cat or not fallback_loc:
        messages.error(request, "Category and locality are required to escalate a post into a Problem Report.")
        return redirect("public:feed")

    report = ProblemReport(
        category=fallback_cat,
        locality=fallback_loc,
        title=post.title or post.content[:120],
        description=post.content,
        image=post.image,
        affected_group="Local Community",
        latitude=post.latitude,
        longitude=post.longitude,
        has_map_pin=post.has_map_pin,
    )
    with transaction.atomic():
        submit_report(report, submitted_by=post.author)
        post.escalated_report = report
        post.save(update_fields=["escalated_report"])

    Notification.notify(
        recipient=post.author,
        actor=request.user,
        verb="escalated your observation into a structured Problem Report",
        category=Notification.Category.CIVIC,
        target_url=f"/reports/track/{report.public_reference}/",
    )

    messages.success(request, "Post escalated to a structured Problem Report for moderation review.")
    return redirect("reports:report_tracking", ref=report.public_reference)
