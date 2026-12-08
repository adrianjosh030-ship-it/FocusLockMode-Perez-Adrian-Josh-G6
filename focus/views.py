from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .forms import CategoryForm, FocusSessionForm
from .models import FocusSession


def is_admin(user):
    return user.is_superuser or user.role == "admin"


def visible_sessions(user):
    """Admins can see every session. Students can only see their own."""
    sessions = FocusSession.objects.select_related("user", "category")
    if is_admin(user):
        return sessions
    return sessions.filter(user=user)


def get_session(request, pk):
    # Someone else's id gives a 404, the same as an id that does not exist,
    # so a student cannot even find out that the other session exists.
    return get_object_or_404(visible_sessions(request.user), pk=pk)


# ---------------------------------------------------------------- list
@login_required
def session_list(request):
    sessions = visible_sessions(request.user)

    status = request.GET.get("status", "")
    if status in dict(FocusSession.STATUS_CHOICES):
        sessions = sessions.filter(status=status)
    else:
        status = ""  # unknown filter value: ignore it

    context = {"sessions": sessions, "is_admin": is_admin(request.user), "status": status}
    return render(request, "focus/session_list.html", context)


# ---------------------------------------------------------------- create
@login_required
@require_http_methods(["GET", "POST"])
def session_create(request):
    if request.method == "POST":
        form = FocusSessionForm(request.POST, user=request.user)
        if form.is_valid():
            session = form.save(commit=False)
            session.user = request.user  # the owner is the logged-in user, never taken from the form
            session.status = FocusSession.PLANNED
            session.save()
            messages.success(request, "Focus session created.")
            return redirect("focus:detail", pk=session.pk)  # redirect after POST
        messages.error(request, "Please fix the errors below.")
    else:
        form = FocusSessionForm(user=request.user)
    return render(request, "focus/session_form.html", {"form": form, "title": "New focus session"})


# ---------------------------------------------------------------- detail
@login_required
def session_detail(request, pk):
    session = get_session(request, pk)
    context = {"s": session, "is_owner": session.user_id == request.user.id}
    return render(request, "focus/session_detail.html", context)


# ---------------------------------------------------------------- update
@login_required
@require_http_methods(["GET", "POST"])
def session_update(request, pk):
    session = get_session(request, pk)

    if session.is_finished:
        messages.error(request, "Finished sessions can't be edited.")
        return redirect("focus:detail", pk=session.pk)

    if request.method == "POST":
        form = FocusSessionForm(request.POST, instance=session, user=session.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Focus session updated.")
            return redirect("focus:detail", pk=session.pk)
        messages.error(request, "Please fix the errors below.")
    else:
        form = FocusSessionForm(instance=session, user=session.user)
    return render(request, "focus/session_form.html", {"form": form, "title": "Edit focus session"})


# ---------------------------------------------------------------- delete
@login_required
@require_http_methods(["GET", "POST"])
def session_delete(request, pk):
    session = get_session(request, pk)
    if request.method == "POST":
        session.delete()
        messages.success(request, "Focus session deleted.")
        return redirect("focus:list")
    # GET only shows the "are you sure?" page. Nothing is deleted.
    return render(request, "focus/session_confirm_delete.html", {"s": session})


# ---------------------------------------------------------------- start / complete / abandon
@login_required
@require_POST
def session_start(request, pk):
    session = get_session(request, pk)

    if session.user_id != request.user.id:
        messages.error(request, "Only the owner of a session can start it.")
    elif session.status != FocusSession.PLANNED:
        messages.error(request, "Only planned sessions can be started.")
    elif FocusSession.objects.filter(user=request.user, status=FocusSession.ACTIVE).exists():
        messages.error(request, "You already have an active session. Finish it first.")
    else:
        session.status = FocusSession.ACTIVE
        session.started_at = timezone.now()
        try:
            with transaction.atomic():
                session.save(update_fields=["status", "started_at"])
            messages.success(request, "Focus mode started. Stay locked in!")
        except IntegrityError:
            # Two clicks arrived at the same time; the database blocked the second one.
            messages.error(request, "You already have an active session. Finish it first.")
    return redirect("focus:detail", pk=session.pk)


def finish_session(request, pk, new_status, success_message):
    """Shared by complete and abandon."""
    session = get_session(request, pk)

    if session.user_id != request.user.id:
        messages.error(request, "Only the owner of a session can finish it.")
    elif session.status != FocusSession.ACTIVE:
        messages.error(request, "Only an active session can be finished.")
    else:
        session.status = new_status
        session.ended_at = timezone.now()
        session.save(update_fields=["status", "ended_at"])
        messages.success(request, success_message)
    return redirect("focus:detail", pk=session.pk)


@login_required
@require_POST
def session_complete(request, pk):
    return finish_session(request, pk, FocusSession.COMPLETED, "Session completed. Nice work!")


@login_required
@require_POST
def session_abandon(request, pk):
    return finish_session(request, pk, FocusSession.ABANDONED, "Session abandoned.")


# ---------------------------------------------------------------- category
@login_required
@require_http_methods(["GET", "POST"])
def category_create(request):
    if request.method == "POST":
        form = CategoryForm(request.POST, user=request.user)
        if form.is_valid():
            category = form.save(commit=False)
            category.user = request.user
            category.save()
            messages.success(request, "Category added.")
            return redirect("focus:create")
        messages.error(request, "Please fix the errors below.")
    else:
        form = CategoryForm(user=request.user)
    return render(request, "focus/category_form.html", {"form": form})
