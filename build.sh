#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate

if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  python manage.py shell -c "
import os
from django.contrib.auth import get_user_model
User = get_user_model()
u = os.environ['DJANGO_SUPERUSER_USERNAME']
e = os.environ.get('DJANGO_SUPERUSER_EMAIL', '')
p = os.environ['DJANGO_SUPERUSER_PASSWORD']
obj, _ = User.objects.get_or_create(username=u, defaults={'email': e, 'is_staff': True, 'is_superuser': True})
obj.is_staff = True
obj.is_superuser = True
if e:
    obj.email = e
obj.set_password(p)
obj.save()
print('Superuser ready:', u)
"
fi

if [ -n "$ELASTICSEARCH_URL" ]; then
  python manage.py reindex_tickets || true
fi
