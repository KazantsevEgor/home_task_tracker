class DataMixin:
    """Общие настройки заголовков и размера страницы для CBV трекера."""

    title_page = None
    paginate_by = 5
    extra_context = None

    def get_mixin_context(self, context, **kwargs):
        context["title"] = self.title_page
        context.update(kwargs)
        return context

    def get_context_data(self, **kwargs):
        return self.get_mixin_context(super().get_context_data(**kwargs))
