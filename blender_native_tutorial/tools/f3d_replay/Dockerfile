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
# The teacher's voice in the Studio (voice.py): Piper, and a voice made from public domain recordings
RUN python3 -m venv /opt/voice && /opt/voice/bin/pip install --no-cache-dir piper-tts==1.9.3 lameenc==1.9.0 \
    && cd /opt/voice && for f in onnx onnx.json; do curl -fsSL -o ljspeech.$f \
         "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/medium/en_US-ljspeech-medium.$f"; done \
    && echo "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22  ljspeech.onnx" | sha256sum -c
ENV VOICE_PYTHON=/opt/voice/bin/python VOICE_MODEL=/opt/voice/ljspeech.onnx
# A part that is too hard for our own search: CADMAGEDDON (arXiv 2611.22563, MIT), one fixed version, with our small patch
ARG CADMAGEDDON_VERSION=368fb87d5ff4c773c0c9ba79a4743c1ade50e813
RUN /opt/cad/bin/pip install --no-cache-dir trimesh==5.2.6 rtree==1.4.1 networkx==3.7 shapely==2.2.0 scipy matplotlib==3.11.2 \
         pillow==13.0.0 pyvista==0.49.3 pykdtree==1.4.3 manifold3d==4.0.0 openai==3.76.1 \
    && mkdir -p /opt/cadmageddon && curl -fsSL "https://github.com/kulibinai/cadmageddon/archive/$CADMAGEDDON_VERSION.tar.gz" \
     | tar -xz -C /opt/cadmageddon --strip-components=1 --exclude='*/assets' --exclude='*/freecad'
COPY bundle_src/tools/csg_first/cadmageddon.patch bundle_src/tools/csg_first/teaching_rules.md /tmp/
RUN apt-get update && apt-get install -y --no-install-recommends patch && rm -rf /var/lib/apt/lists/* \
    && cd /opt/cadmageddon && patch -p1 < /tmp/cadmageddon.patch \
    && (echo; cat /tmp/teaching_rules.md) >> prompts/reconstruction.md && /opt/cad/bin/python agent_run.py --help > /dev/null \
    && /opt/cad/bin/python -m compileall -q .
ENV CADMAGEDDON=/opt/cadmageddon
ENV CAD_PYTHON=/opt/cad/bin/python BLENDER=/opt/blender/blender PORT=8080 PYTHONUNBUFFERED=1 PLAYER_PROFILE=/app/profile
COPY bundle_src /app
WORKDIR /app/tools/f3d_replay
COPY replay.py plan_exec.py to_lesson.py blend_to_player.py recording_to_lesson.py modules.py place_parts.py whole_sets.py capture_view.py voice.py server.py ./
RUN useradd -m replay \
    && BLENDER_USER_RESOURCES=/app/profile python3 /app/puree_ui/build_native.py --install --blender /opt/blender/blender \
    && chown -R replay /app/profile
USER replay
# the list of fonts is made once here, not in every container
RUN /opt/cad/bin/python -c "import matplotlib.pyplot as p; p.figure().text(0, 0, 'x'); p.savefig('/tmp/x.png')" && rm /tmp/x.png
EXPOSE 8080
CMD ["python3", "server.py"]
