"""🧪 Endpoints internos para probar monitoreo y alarmas (no aparecen en /help ni en /docs).

- GET /error : responde 500
- GET /slow  : tarda 5 segundos en responder
- GET /cpu   : consume CPU en todos los núcleos durante unos segundos
- GET /mem   : reserva memoria durante unos segundos y luego la libera
"""

import asyncio
import multiprocessing
import os
import time

from fastapi import APIRouter, Query

router = APIRouter(include_in_schema=False)

CPUS = os.cpu_count() or 1


@router.get("/error")
def error():
    raise RuntimeError("🧪 Error de prueba intencional (/error)")


@router.get("/slow")
async def slow():
    start = time.perf_counter()
    await asyncio.sleep(5)
    return {"message": "🐢 Respuesta lenta", "seconds": round(time.perf_counter() - start, 2)}


# FUNCTION - Mantiene un núcleo al 100% durante los segundos indicados
def burn(seconds):
    end = time.perf_counter() + seconds
    x = 0
    while time.perf_counter() < end:
        x = (x * 31 + 7) % 1_000_003


@router.get("/cpu")
def cpu(seconds: int = Query(10, ge=1, le=120), workers: int = Query(CPUS, ge=1, le=CPUS)):
    # Procesos separados para usar varios núcleos sin bloquear la API (el GIL limitaría a uno)
    ctx = multiprocessing.get_context("spawn")
    procs = [ctx.Process(target=burn, args=(seconds,)) for _ in range(workers)]
    start = time.perf_counter()
    for p in procs:
        p.start()
    for p in procs:
        p.join()
    return {"message": "🔥 CPU consumida", "workers": workers, "seconds": round(time.perf_counter() - start, 2)}


@router.get("/mem")
def mem(mb: int = Query(256, ge=1, le=2048), seconds: int = Query(30, ge=1, le=300)):
    # Rellena la memoria (no solo la reserva) para que el uso real (RSS) suba
    block = b"\x01" * (mb * 1024 * 1024)
    time.sleep(seconds)
    del block
    return {"message": "🧠 Memoria consumida y liberada", "mb": mb, "seconds": seconds}
