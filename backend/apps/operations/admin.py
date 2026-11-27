from django.contrib import admin
from django.apps import apps as django_apps

for model in django_apps.get_app_config(__name__.split(".")[1]).get_models():
    try:
        admin.site.register(model)
    except admin.sites.AlreadyRegistered:
        pass
