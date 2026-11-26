from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count
from django.views.decorators.http import require_POST
from .models import Community, CommunityMembership, Post, PostComment
from apps.accounts.models import Notification
from apps.taxonomy.models import Category
from apps.geography.models import Locality
from apps.reports.models import ProblemReport
from apps.moderation.models import ModerationCase
from apps.challenges.models import Challenge


def communities_list_view(request):
    """Discover geographic and interest-based civic communities."""
    query = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "")
    locality_id = request.GET.get("locality", "")

    communities = (
        Community.objects.filter(is_active=True)
        .select_related("category", "locality", "created_by")
        .annotate(num_members=Count("memberships", distinct=True), num_posts=Count("posts", distinct=True))
    )

    if query:
        communities = communities.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category_slug:
        communities = communities.filter(category__slug=category_slug)
    if locality_id:
        communities = communities.filter(locality_id=locality_id)

    joined_ids = set()
    if request.user.is_authenticated:
        joined_ids = set(
            CommunityMembership.objects.filter(user=request.user).values_list("community_id", flat=True)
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
    community = get_object_or_404(
        Community.objects.select_related("category", "locality", "created_by"),
        slug=slug,
        is_active=True,
    )
    posts = (
        community.posts.select_related("author", "category", "locality", "escalated_report")
        .prefetch_related("likes", "comments__author")
        .order_by("-created_at")[:30]
    )
    memberships = community.memberships.select_related("user", "user__profile").prefetch_related("user__profile__skills")[:24]

    is_member = False
    if request.user.is_authenticated:
        is_member = CommunityMembership.objects.filter(community=community, user=request.user).exists()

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
        "related_challenges": related_challenges,
    })


@login_required
@require_POST
def toggle_community_membership_htmx(request, slug):
    community = get_object_or_404(Community, slug=slug, is_active=True)
    membership = CommunityMembership.objects.filter(community=community, user=request.user).first()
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

        community = Community.objects.create(
            name=name,
            description=description,
            category_id=category_id,
            locality_id=locality_id,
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
    title = request.POST.get("title", "").strip()
    post_type = request.POST.get("post_type", Post.PostType.OBSERVATION)
    category_id = request.POST.get("category_id") or None
    locality_id = request.POST.get("locality_id") or None
    community_id = request.POST.get("community_id") or None
    lat = request.POST.get("latitude")
    lng = request.POST.get("longitude")
    image_file = request.FILES.get("image")

    if post_type not in dict(Post.PostType.choices):
        post_type = Post.PostType.OBSERVATION

    if not content:
        messages.error(request, "Post content cannot be empty.")
        return redirect(request.META.get("HTTP_REFERER", "public:feed"))

    post = Post.objects.create(
        author=request.user,
        post_type=post_type,
        title=title,
        content=content,
        image=image_file,
        category_id=category_id,
        locality_id=locality_id,
        community_id=community_id,
        latitude=float(lat) if lat else None,
        longitude=float(lng) if lng else None,
        has_map_pin=bool(lat and lng),
    )

    if request.headers.get("HX-Request") and not request.headers.get("HX-Boosted"):
        return render(request, "public/partials/feed_post_card.html", {
            "item": post,
            "is_just_posted": True,
        })

    messages.success(request, "Post shared with the community.")
    return redirect(request.META.get("HTTP_REFERER", "public:feed"))


@login_required
@require_POST
def toggle_post_like_htmx(request, ref):
    post = get_object_or_404(Post, public_reference=ref)
    if post.likes.filter(id=request.user.id).exists():
        post.likes.remove(request.user)
        is_liked = False
    else:
        post.likes.add(request.user)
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


@login_required
@require_POST
def add_post_comment_htmx(request, ref):
    post = get_object_or_404(Post, public_reference=ref)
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

    if post.escalated_report:
        messages.info(request, "This post has already been escalated to a formal Problem Report.")
        return redirect("reports:report_tracking", ref=post.escalated_report.public_reference)

    fallback_cat = post.category or Category.objects.filter(is_active=True).first()
    fallback_loc = post.locality or getattr(request.user.profile, "locality", None) or Locality.objects.filter(is_active=True).first()

    if not fallback_cat or not fallback_loc:
        messages.error(request, "Category and locality are required to escalate a post into a Problem Report.")
        return redirect("public:feed")

    report = ProblemReport.objects.create(
        submitted_by=post.author,
        category=fallback_cat,
        locality=fallback_loc,
        title=post.title or post.content[:120],
        description=post.content,
        image=post.image,
        affected_group="Local Community",
        latitude=post.latitude,
        longitude=post.longitude,
        has_map_pin=post.has_map_pin,
        status=ProblemReport.Status.SUBMITTED,
    )
    ModerationCase.objects.create(
        report=report,
        status=ModerationCase.Status.OPEN,
        priority=ModerationCase.Priority.MEDIUM,
    )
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
