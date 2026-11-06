from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def query_replace(context, **kwargs):
    query = context["request"].GET.copy()
    query.pop("page", None)
    for k, v in kwargs.items():
        if v == "" and k != "city":
            query.pop(k, None)
        else:
            query[k] = v
    return "?" + query.urlencode()


@register.simple_tag(takes_context=True)
def query_remove(context, name, value):
    query = context["request"].GET.copy()
    remaining = [item for item in query.getlist(name) if item != str(value)]
    if remaining:
        query.setlist(name, remaining)
    elif name == "city":
        query["city"] = ""
    else:
        query.pop(name, None)
    query.pop("page", None)
    return "?" + query.urlencode()


@register.filter
def initials(value):
    return "".join(w[0] for w in str(value).split()[:2]).upper()
