FROM python:3.12-slim

# Create a dedicated unprivileged user/group (uid/gid 65534 = "nobody")
RUN groupadd --gid 65534 sandbox \
 && useradd  --uid 65534 --gid 65534 \
             --no-create-home --shell /bin/false sandbox

WORKDIR /sandbox

# glibc allocator hardening:
#   MALLOC_ARENA_MAX=1    – single arena, reduces virtual-memory bloat
#   MALLOC_MMAP_THRESHOLD_=131072 – route large allocs through mmap so the
#                                   kernel can reclaim them promptly
ENV MALLOC_ARENA_MAX=1 \
    MALLOC_MMAP_THRESHOLD_=131072 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER sandbox

# Code is passed as the first positional argument: docker run aegis-sandbox "<code>"
ENTRYPOINT ["python", "-c"]
