"""Примесь для классовых представлений FestCity (ПР13)."""


class DataMixin:
    """Единый заголовок страницы и дополнительный контекст для CBV.

    Наследники задают `title_page`, а при необходимости — `extra_context`.
    Примесь стоит первой в списке наследования: её `get_context_data()`
    вызывается после метода базового представления и успевает дополнить
    уже собранный контекст (`festivals`, `page_obj`, `form` и т. д.).
    """

    title_page = None
    extra_context = None

    def get_mixin_context(self, context, **kwargs):
        """Добавить заголовок и дополнительные значения в контекст."""
        if self.title_page:
            context.setdefault("title", self.title_page)
        if self.extra_context:
            context.update(self.extra_context)
        context.update(kwargs)
        return context

    def get_context_data(self, **kwargs):
        """Собрать контекст базового класса и применить примесь."""
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(context)
