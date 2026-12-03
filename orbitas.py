"""
¿Cada cuánto mira SAOCOM a cada provincia?

Propagador orbital propio (Kepler + perturbación J2) para la constelación
SAOCOM 1A/1B, trazas sobre el terreno y mapa de revisita sobre Argentina.

No usa librerías de astrodinámica: la física está escrita a mano.

Uso:
    python orbitas.py
Genera las figuras en ./figuras
"""

import json
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.path import Path as MplPath
from matplotlib.colors import LinearSegmentedColormap

# ----------------------------------------------------------------------------
# Constantes físicas
# ----------------------------------------------------------------------------
MU = 398600.4418          # km^3/s^2, parámetro gravitatorio terrestre
RE = 6378.137             # km, radio ecuatorial
J2 = 1.08262668e-3        # achatamiento terrestre
OMEGA_E = 7.2921159e-5    # rad/s, rotación terrestre

# ----------------------------------------------------------------------------
# Órbita aproximada de SAOCOM (heliosincrónica, ~620 km)
# Los valores son aproximados: el objetivo es la física, no la efeméride exacta.
# ----------------------------------------------------------------------------
ALTITUD = 620.0                  # km
INCLINACION = np.radians(97.89)  # rad
A = RE + ALTITUD                 # semieje mayor (órbita circular)
N = np.sqrt(MU / A**3)           # movimiento medio, rad/s

# Deriva del nodo ascendente por J2 (debería dar ~ +0.9856 °/día: heliosincronía)
RAAN_DOT = -1.5 * N * J2 * (RE / A) ** 2 * np.cos(INCLINACION)
# Deriva del argumento de latitud u = ω + M por J2 (órbita circular):
#   dω/dt = 3/4 n J2 (Re/a)^2 (5 cos²i - 1)
#   dM/dt = n [1 + 3/4 J2 (Re/a)^2 (3 cos²i - 1)]
U_DOT = N * (1 + 0.75 * J2 * (RE / A) ** 2 * (8 * np.cos(INCLINACION) ** 2 - 2))

SATELITES = {"SAOCOM 1A": 0.0, "SAOCOM 1B": np.pi}  # misma órbita, desfasados 180°

# Acceso del radar (SAR): franja de distancias al nadir que puede iluminar
DIST_MIN_KM = 200.0
DIST_MAX_KM = 650.0

AQUI = Path(__file__).parent
FIG = AQUI / "figuras"
FIG.mkdir(exist_ok=True)

COLORES = {"SAOCOM 1A": "#ffb703", "SAOCOM 1B": "#8ecae6"}
FONDO = "#0b1320"


# ----------------------------------------------------------------------------
# Propagación
# ----------------------------------------------------------------------------
def propagar(t, desfase, raan0=np.radians(-80.0), j2=True):
    """Latitud y longitud (grados) del punto subsatelital para tiempos t [s].

    Con j2=False la Tierra se trata como una esfera perfecta (Kepler puro):
    el plano orbital queda fijo en el espacio y u avanza con el movimiento medio n.
    """
    u_dot, raan_dot = (U_DOT, RAAN_DOT) if j2 else (N, 0.0)
    u = desfase + u_dot * t                 # argumento de latitud
    raan = raan0 + raan_dot * t             # nodo ascendente (deriva por J2)
    # Posición en el marco inercial (órbita circular)
    x = A * (np.cos(raan) * np.cos(u) - np.sin(raan) * np.sin(u) * np.cos(INCLINACION))
    y = A * (np.sin(raan) * np.cos(u) + np.cos(raan) * np.sin(u) * np.cos(INCLINACION))
    z = A * (np.sin(u) * np.sin(INCLINACION))
    # Rotación de la Tierra: paso a coordenadas fijas a la Tierra
    theta = OMEGA_E * t
    xe = np.cos(theta) * x + np.sin(theta) * y
    ye = -np.sin(theta) * x + np.cos(theta) * y
    lat = np.degrees(np.arcsin(z / A))
    lon = np.degrees(np.arctan2(ye, xe))
    return lat, lon


def distancia_km(lat1, lon1, lat2, lon2):
    """Distancia sobre la superficie (gran círculo), en km. Admite broadcasting."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(lon2 - lon1)
    c = np.sin(p1) * np.sin(p2) + np.cos(p1) * np.cos(p2) * np.cos(dl)
    return RE * np.arccos(np.clip(c, -1, 1))


# ----------------------------------------------------------------------------
# Geografía
# ----------------------------------------------------------------------------
def leer_poligonos(archivo):
    """Devuelve {nombre: [arrays Nx2 (lon, lat)]} a partir de un GeoJSON."""
    datos = json.loads((AQUI / "datos" / archivo).read_text(encoding="utf-8"))
    salida = {}
    for f in datos["features"]:
        nombre = f["properties"].get("name") or f["properties"].get("NAME")
        geom = f["geometry"]
        polis = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        salida[nombre] = [np.array(p[0]) for p in polis]
    return salida


def dibujar_mapa(ax, sudamerica, provincias, color_borde="#5c6b80"):
    for anillos in sudamerica.values():
        for r in anillos:
            ax.fill(r[:, 0], r[:, 1], color="#16243a", zorder=1)
            ax.plot(r[:, 0], r[:, 1], color="#2b3d57", lw=0.5, zorder=2)
    for anillos in provincias.values():
        for r in anillos:
            ax.plot(r[:, 0], r[:, 1], color=color_borde, lw=0.6, zorder=3)


def estilo(ax, xlim=(-80, -48), ylim=(-57, -18)):
    ax.set_facecolor(FONDO)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect(1 / np.cos(np.radians(-37)))
    ax.tick_params(colors="#8899aa", labelsize=8)
    for s in ax.spines.values():
        s.set_color("#2b3d57")


# ----------------------------------------------------------------------------
# 1) Animación de trazas
# ----------------------------------------------------------------------------
def animar_trazas(sudamerica, provincias, horas=24, paso_s=20):
    t = np.arange(0, horas * 3600, paso_s)
    trazas = {s: propagar(t, d) for s, d in SATELITES.items()}

    fig, ax = plt.subplots(figsize=(6, 7.2), facecolor=FONDO)
    estilo(ax)
    dibujar_mapa(ax, sudamerica, provincias)
    titulo = ax.set_title("", color="white", fontsize=12, pad=10)

    # Cortes de línea donde la traza sale de la ventana o salta de longitud
    def con_cortes(lat, lon):
        lat, lon = lat.copy(), lon.copy()
        fuera = (lon < -84) | (lon > -44)
        salto = np.r_[False, np.abs(np.diff(lon)) > 5]
        lat[fuera | salto] = np.nan
        lon[fuera | salto] = np.nan
        return lat, lon

    trazas_c = {s: con_cortes(*v) for s, v in trazas.items()}

    # Círculo de alcance del radar alrededor del nadir (650 km)
    ang = np.linspace(0, 2 * np.pi, 80)
    r_deg = np.degrees(DIST_MAX_KM / RE)

    estela, brillo, punto, alcance = {}, {}, {}, {}
    for s in SATELITES:
        brillo[s], = ax.plot([], [], color=COLORES[s], lw=5, alpha=0.10, zorder=4)
        estela[s], = ax.plot([], [], color=COLORES[s], lw=1.3, alpha=0.85, zorder=4)
        alcance[s], = ax.fill([], [], color=COLORES[s], alpha=0.16, zorder=5)
        punto[s], = ax.plot([], [], "o", ms=7, color=COLORES[s], zorder=6,
                            markeredgecolor="white", markeredgewidth=0.8, label=s)
    ax.legend(loc="lower left", facecolor=FONDO, edgecolor="#2b3d57",
              labelcolor="white", fontsize=8)
    ax.text(-79.5, -18.8, "zona sombreada: lo que el radar puede ver",
            color="#8899aa", fontsize=7, zorder=7)

    # Cámara lenta cuando algún satélite pasa sobre la región, rápida el resto del tiempo
    sobre = np.zeros(len(t), bool)
    for lat, lon in trazas.values():
        sobre |= (lon > -82) & (lon < -46) & (lat > -60) & (lat < -15)
    cuadros, i = [], 0
    while i < len(t):
        cuadros.append(i)
        i += 1 if sobre[i] else 60
    cuadros = np.array(cuadros)

    def actualizar(k):
        i = cuadros[k]
        for s in SATELITES:
            lat, lon = trazas_c[s]
            estela[s].set_data(lon[: i + 1], lat[: i + 1])
            brillo[s].set_data(lon[max(0, i - 120): i + 1], lat[max(0, i - 120): i + 1])
            la, lo = trazas[s][0][i], trazas[s][1][i]
            punto[s].set_data([lo], [la])
            cx = lo + r_deg * np.cos(ang) / np.cos(np.radians(la))
            cy = la + r_deg * np.sin(ang)
            alcance[s].set_xy(np.c_[cx, cy])
        h = t[i] / 3600
        titulo.set_text(f"Trazas SAOCOM 1A / 1B   ·   {int(h):02d}:{int(h % 1 * 60):02d} h")
        return list(estela.values()) + list(punto.values()) + [titulo]

    anim = FuncAnimation(fig, actualizar, frames=len(cuadros), blit=False)
    anim.save(FIG / "trazas.gif", writer=PillowWriter(fps=18), dpi=90)
    plt.close(fig)


# ----------------------------------------------------------------------------
# 2) Mapa de revisita
# ----------------------------------------------------------------------------
def calcular_accesos(dias=16, paso_s=30, res=0.2):
    """Cuenta, para cada punto de una grilla, cuántas pasadas distintas lo pueden ver."""
    lons = np.arange(-74, -53 + res, res)
    lats = np.arange(-55.5, -21 + res, res)
    LON, LAT = np.meshgrid(lons, lats)
    accesos = np.zeros_like(LON, dtype=int)

    t = np.arange(0, dias * 86400, paso_s)
    periodo = 2 * np.pi / U_DOT
    for s, d in SATELITES.items():
        lat, lon = propagar(t, d)
        en_zona = (lat > -62) & (lat < -14) & (lon > -82) & (lon < -45)
        # Cada pasada = una vuelta orbital y un sentido (ascendente/descendente)
        vuelta = np.floor((d + U_DOT * t) / (2 * np.pi)).astype(int)
        sube = np.gradient(lat) > 0
        id_pasada = vuelta * 2 + sube
        for p in np.unique(id_pasada[en_zona]):
            idx = np.where(en_zona & (id_pasada == p))[0]
            dist = distancia_km(LAT[..., None], LON[..., None], lat[idx], lon[idx])
            dmin = dist.min(axis=-1)
            # El radar mira de costado: necesita que el nadir pase a una distancia
            # entre DIST_MIN y DIST_MAX del punto
            visible = ((dist >= DIST_MIN_KM) & (dist <= DIST_MAX_KM)).any(axis=-1)
            accesos += visible & (dmin <= DIST_MAX_KM)
    return LON, LAT, accesos / dias, periodo


def mascara_argentina(LON, LAT, provincias):
    puntos = np.c_[LON.ravel(), LAT.ravel()]
    dentro = np.zeros(len(puntos), bool)
    por_prov = {}
    for nombre, anillos in provincias.items():
        m = np.zeros(len(puntos), bool)
        for r in anillos:
            m |= MplPath(r).contains_points(puntos)
        por_prov[nombre] = m.reshape(LON.shape)
        dentro |= m
    return dentro.reshape(LON.shape), por_prov


def graficar_revisita(sudamerica, provincias):
    LON, LAT, por_dia, periodo = calcular_accesos()
    dentro, por_prov = mascara_argentina(LON, LAT, provincias)

    cmap = LinearSegmentedColormap.from_list(
        "saocom", ["#1d3557", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51"])
    fig, ax = plt.subplots(figsize=(6, 7.6), facecolor=FONDO)
    estilo(ax, xlim=(-76, -51), ylim=(-56, -20.5))
    dibujar_mapa(ax, sudamerica, {}, color_borde="#5c6b80")
    img = np.where(dentro, por_dia, np.nan)
    pc = ax.pcolormesh(LON, LAT, img, cmap=cmap, shading="auto", zorder=2.5)
    for anillos in provincias.values():
        for r in anillos:
            ax.plot(r[:, 0], r[:, 1], color="#0b1320", lw=0.7, zorder=3)
    cb = fig.colorbar(pc, ax=ax, fraction=0.04, pad=0.02)
    cb.set_label("oportunidades de observación por día", color="white", fontsize=9)
    cb.ax.tick_params(colors="#8899aa", labelsize=8)
    ax.set_title("¿Cuántas veces por día puede mirar SAOCOM cada lugar?",
                 color="white", fontsize=11, pad=10)
    fig.savefig(FIG / "mapa_revisita.png", dpi=150, bbox_inches="tight", facecolor=FONDO)
    plt.close(fig)

    # Ranking por provincia: tiempo medio entre oportunidades (horas)
    filas = []
    for nombre, m in por_prov.items():
        if m.sum() == 0:
            continue
        v = por_dia[m].mean()
        filas.append((nombre, 24 / v))
    filas.sort(key=lambda x: x[1])
    nombres, horas = zip(*filas)

    fig, ax = plt.subplots(figsize=(7, 7.5), facecolor=FONDO)
    ax.set_facecolor(FONDO)
    colores = cmap(1 - (np.array(horas) - min(horas)) / (max(horas) - min(horas) + 1e-9))
    ax.barh(nombres, horas, color=colores)
    ax.invert_yaxis()
    for i, h in enumerate(horas):
        ax.text(h + 0.1, i, f"{h:.1f} h", va="center", color="white", fontsize=8)
    ax.set_xlabel("horas promedio entre oportunidades de observación", color="white")
    ax.set_title("Revisita de la constelación SAOCOM por provincia",
                 color="white", fontsize=11)
    ax.tick_params(colors="#c8d3df", labelsize=8)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.savefig(FIG / "revisita_provincias.png", dpi=150, bbox_inches="tight", facecolor=FONDO)
    plt.close(fig)
    return filas, periodo


if __name__ == "__main__":
    sudamerica = leer_poligonos("sudamerica.geojson")
    provincias = leer_poligonos("provincias_argentina.geojson")

    print(f"Período orbital: {2 * np.pi / U_DOT / 60:.1f} min")
    print(f"Deriva del nodo por J2: {np.degrees(RAAN_DOT) * 86400:.4f} °/día "
          f"(heliosincrónica = 0.9856 °/día)")

    animar_trazas(sudamerica, provincias)
    filas, _ = graficar_revisita(sudamerica, provincias)
    print("\nHoras promedio entre oportunidades de observación:")
    for nombre, h in filas:
        print(f"  {nombre:<25s} {h:5.1f} h")
