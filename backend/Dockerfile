FROM ghcr.io/intuitem/ciso-assistant-community/backend:v4.1.3
USER root
WORKDIR /code
COPY backend/khett khett
COPY backend/khett_settings.py backend/khett_urls.py ./
COPY backend/patch_upstream.py /code/khett-patch-upstream.py
RUN python /code/khett-patch-upstream.py
COPY deploy/backend-start.sh /code/khett-start.sh
ENV DJANGO_SETTINGS_MODULE=khett_settings
USER 1001:1001
ENTRYPOINT ["bash","/code/khett-start.sh"]
