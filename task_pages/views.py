from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, F, Min, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from tracker.utils import DataMixin

from .forms import SORTS, DueDateForm, TaskFilterForm, TaskForm
from .models import Category, Task


class TaskListView(DataMixin, ListView):
    model = Task
    template_name = "task_pages/task_list.html"
    context_object_name = "tasks"
    title_page = "Задачи"
    ordering = SORTS["deadline"]
    allow_empty = True
    http_method_names = ["get"]

    def get_queryset(self):
        self.form = TaskFilterForm(self.request.GET or None)
        queryset = Task.objects.with_category()
        self.filters = {}
        if self.form.is_bound:
            if not self.form.is_valid():
                return queryset.none()
            self.filters = self.form.cleaned_data
        data = self.filters
        category = data.get("category")
        if category:
            queryset = queryset.filter(category=category)
        status = data.get("status")
        if status == "active":
            queryset = queryset.active()
        elif status == "completed":
            queryset = queryset.completed()
        elif status == "cancelled":
            queryset = queryset.cancelled()
        elif status == "overdue":
            queryset = queryset.overdue()
        if data.get("q"):
            if data.get("search_in") == "name":
                queryset = queryset.filter(name__icontains=data["q"])
            else:
                queryset = queryset.filter(
                    Q(name__icontains=data["q"])
                    | Q(category__name__icontains=data["q"])
                )
        if data.get("date"):
            queryset = queryset.filter(deadline__lte=data["date"])
        if data.get("from_date"):
            queryset = queryset.filter(deadline__gte=data["from_date"])
        return queryset.order_by(*SORTS.get(data.get("sort"), self.ordering))

    def paginate_queryset(self, queryset, page_size):
        # Сохраняем обработку неверного номера страницы из предыдущей версии.
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get("page"))
        return paginator, page, page.object_list, page.has_other_pages()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = self.form
        context["selected_category"] = self.filters.get("category")
        context["invalid_date"] = bool(self.form.errors.get("date"))
        context["sort"] = self.filters.get("sort") or "deadline"
        context["tracker_active_count"] = Task.objects.active().count()
        return context


@require_http_methods(["GET"])
def tasks_related_data(request):
    tasks_list = (
        Task.objects.annotate(
            category_name=F("category__name"),
        )
        .values(
            "id",
            "name",
            "category_name",
            "deadline",
        )
        .order_by("deadline", "id")
    )
    return render(
        request,
        "task_pages/task_related_data.html",
        {
            "tasks": tasks_list,
        },
    )


class TaskDetailView(DataMixin, DetailView):
    queryset = Task.objects.with_category().select_related("owner")
    template_name = "task_pages/task_detail.html"
    context_object_name = "task"
    pk_url_kwarg = "task_id"

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request, *args, **kwargs)
        except Http404:
            context = self.get_mixin_context({}, title="Задача не найдена")
            return self.render_to_response(context, status=404)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = self.object.name
        context["related_tasks"] = (
            self.object.category.tasks.exclude(pk=self.object.pk)
            .select_related("category")[:3]
        )
        return context


def active_tasks(request):
    tasks_list = (
        Task.objects.with_category()
        .active()
        .order_by(
            "deadline",
            "id",
        )
    )
    return render(
        request,
        "task_pages/active_tasks.html",
        {"tasks": tasks_list},
    )


def tasks_due(request):
    form = DueDateForm(request.GET or None)
    tasks_list = Task.objects.none()
    if form.is_bound and form.is_valid():
        tasks_list = (
            Task.objects.with_category()
            .due_by(
                form.cleaned_data["date"],
            )
            .order_by("deadline", "id")
        )
    return render(
        request,
        "task_pages/tasks_due.html",
        {
            "form": form,
            "tasks": tasks_list,
            "due_date": request.GET.get("date"),
            "invalid_date": bool(form.errors),
        },
    )


def statistics(request):
    summary = Task.objects.aggregate(
        total_count=Count("id"),
        active_count=Count("id", filter=Q(status=Task.Status.ACTIVE)),
        cancelled_count=Count("id", filter=Q(status=Task.Status.CANCELLED)),
        completed_count=Count("id", filter=Q(status=Task.Status.COMPLETED)),
        overdue_count=Count(
            "id",
            filter=Q(
                status=Task.Status.ACTIVE,
                deadline__lt=timezone.localdate(),
            ),
        ),
    )
    nearest = Task.objects.active().aggregate(
        nearest_deadline=Min("deadline"),
    )
    by_category = Category.objects.annotate(
        category_name=F("name"),
        tasks_count=Count("tasks"),
        completed_count=Count(
            "tasks",
            filter=Q(tasks__status=Task.Status.COMPLETED),
        ),
    ).order_by("-tasks_count", "name")
    busy_categories = by_category.filter(tasks_count__gt=1)
    empty_categories = Category.objects.filter(tasks__isnull=True).values_list(
        "name",
        flat=True,
    )
    return render(
        request,
        "task_pages/statistics.html",
        {
            "summary": summary,
            "nearest_deadline": nearest["nearest_deadline"],
            "by_category": by_category,
            "busy_categories": busy_categories,
            "empty_categories": empty_categories,
        },
    )


class TaskCreateView(DataMixin, SuccessMessageMixin, CreateView):
    model = Task
    form_class = TaskForm
    template_name = "task_pages/task_form.html"
    title_page = "Новая задача"
    success_message = "Задача создана."
    http_method_names = ["get", "post"]

    def form_valid(self, form):
        if self.request.user.is_authenticated:
            form.instance.owner = self.request.user
        return super().form_valid(form)


class TaskUpdateView(DataMixin, SuccessMessageMixin, UpdateView):
    model = Task
    form_class = TaskForm
    template_name = "task_pages/task_form.html"
    context_object_name = "task"
    pk_url_kwarg = "task_id"
    title_page = "Редактирование задачи"
    success_message = "Изменения сохранены."
    http_method_names = ["get", "post"]


@require_POST
def task_cancel(request, task_id):
    task = get_object_or_404(Task, pk=task_id)
    changed = (
        Task.objects.active()
        .filter(pk=task.pk)
        .update(
            status=Task.Status.CANCELLED,
        )
    )
    if changed:
        messages.success(request, "Задача отменена.")
    else:
        messages.info(request, "Отменить можно только активную задачу.")
    return redirect(task)


@require_http_methods(["GET", "POST"])
def task_delete(request, task_id):
    task = get_object_or_404(Task, pk=task_id)
    if request.method == "POST":
        task.delete()
        messages.success(request, "Задача удалена.")
        return redirect("tasks:list")
    return render(
        request,
        "task_pages/task_confirm_delete.html",
        {"task": task},
    )
