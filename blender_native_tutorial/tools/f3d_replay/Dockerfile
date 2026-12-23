# Headless Blender replay service (see server.py). Build from this folder:
#   ./prepare_image.sh          (copies ../../src/native_tutorial into bundle_src/)
#   docker build -t excadmple-replay .
FROM ubuntu:24.04
ARG BLENDER_URL=https://download.blender.org/release/Blender5.3/blender-5.3.0-linux-x64.tar.xz
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl xz-utils python3 \
      libx11-6 libxrender1 libxfixes3 libxi6 libxkbcommon0 libxext6 libsm6 libice6 libgl1 libegl1 \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/blender \
    && curl -fsSL "$BLENDER_URL" | tar -xJ -C /opt/blender --strip-components=1
ENV BLENDER=/opt/blender/blender PORT=8080 PYTHONUNBUFFERED=1
WORKDIR /app/tools/f3d_replay
COPY replay.py plan_exec.py to_lesson.py blend_to_player.py recording_to_lesson.py server.py ./
COPY bundle_src /app/src
RUN useradd -m replay
USER replay
EXPOSE 8080
CMD ["python3", "server.py"]
