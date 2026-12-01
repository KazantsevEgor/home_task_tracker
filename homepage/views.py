from django.views.generic import TemplateView

from tracker.utils import DataMixin


class HomePageView(DataMixin, TemplateView):
    template_name = "homepage/index.html"
    title_page = "Главная"
