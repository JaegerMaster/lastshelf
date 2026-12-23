# The Last Shelf in a container (the app).
#   docker build -t lastshelf .
FROM python:3.12-slim
RUN pip install --no-cache-dir libtorrent \
 && useradd -m -u 1000 lastshelf
WORKDIR /app
COPY lastshelf_nucleo.py lastshelf.py motor_piezas.py share_mine.py ui.html ./
USER lastshelf
ENV LASTSHELF_DATA=/data LASTSHELF_HOST=0.0.0.0 PYTHONUNBUFFERED=1
# 8765: the interface · 6891: the piece engine (BitTorrent)
EXPOSE 8765 6891/tcp 6891/udp
CMD ["python", "-I", "lastshelf.py", "--no-browser"]
