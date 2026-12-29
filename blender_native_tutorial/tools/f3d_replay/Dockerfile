# Headless Blender replay service (see server.py). Build from this folder:
#   ./prepare_image.sh          (copies the tutorial package and player build into bundle_src/)
#   docker build -t excadmple-replay .
FROM ubuntu:24.04
ARG BLENDER_URL=https://download.blender.org/release/Blender5.3/blender-5.3.0-linux-x64.tar.xz
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl xz-utils python3 python3-venv \
      libx11-6 libxrender1 libxfixes3 libxi6 libxkbcommon0 libxext6 libsm6 libice6 libgl1 libegl1 \
      libxxf86vm1 libxkbcommon-x11-0 libgl1-mesa-dri xvfb xauth imagemagick \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/blender \
    && curl -fsSL "$BLENDER_URL" | tar -xJ -C /opt/blender --strip-components=1
# STEP files are read with a CAD kernel, in a Python of its own
RUN python3 -m venv /opt/cad && /opt/cad/bin/pip install --no-cache-dir cadquery==2.8.0 && /opt/cad/bin/python -c "import cadquery"
ENV CAD_PYTHON=/opt/cad/bin/python BLENDER=/opt/blender/blender PORT=8080 PYTHONUNBUFFERED=1 PLAYER_PROFILE=/app/profile
COPY bundle_src /app
WORKDIR /app/tools/f3d_replay
COPY replay.py plan_exec.py to_lesson.py blend_to_player.py recording_to_lesson.py place_parts.py capture_view.py server.py ./
RUN useradd -m replay \
    && BLENDER_USER_RESOURCES=/app/profile python3 /app/puree_ui/build_native.py --install --blender /opt/blender/blender \
    && chown -R replay /app/profile
USER replay
EXPOSE 8080
CMD ["python3", "server.py"]
