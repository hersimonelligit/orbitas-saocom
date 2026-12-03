"""
¿Qué pasaría si la Tierra fuera una esfera perfecta?

Compara 200 vueltas de la constelación SAOCOM con y sin la perturbación J2
(achatamiento terrestre): revisita por provincia, peor espera entre
observaciones, hora solar del pasaje y separación de las trazas.

Uso:
    python comparacion_j2.py
Genera las figuras en ./figuras (requiere orbitas.py en la misma carpeta).
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from orbitas import (A, N, U_DOT, RAAN_DOT, INCLINACION, OMEGA_E, SATELITES,
                     DIST_MIN_KM, DIST_MAX_KM, FIG, FONDO, propagar, distancia_km,
                     leer_poligonos, dibujar_mapa, estilo, mascara_argentina)

VUELTAS = 200
PERIODO = 2 * np.pi / U_DOT                 # período nodal con J2
T_TOTAL = VUELTAS * PERIODO                 # ~13,5 días
PASO = 30.0                                 # s
DIA = 86400.0
ANIO = 365.25 * DIA
CASOS = {"con J2 (Tierra achatada)": True, "sin J2 (Tierra esférica)": False}
COLOR = {True: "#ffb703", False: "#8ecae6"}
CMAP = LinearSegmentedColormap.from_list(
    "saocom", ["#1d3557", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51"])


def pasadas(j2, LON, LAT):
    """Para cada pasada sobre la región: tiempo medio y qué puntos de la grilla ve."""
    t = np.arange(0, T_TOTAL, PASO)
    u_dot = U_DOT if j2 else N
    lista = []
    for d in SATELITES.values():
        lat, lon = propagar(t, d, j2=j2)
        en_zona = (lat > -62) & (lat < -14) & (lon > -82) & (lon < -45)
        vuelta = np.floor((d + u_dot * t) / (2 * np.pi)).astype(int)
        sube = np.gradient(lat) > 0
        id_p = vuelta * 2 + sube
        for p in np.unique(id_p[en_zona]):
            idx = np.where(en_zona & (id_p == p))[0]
            dist = distancia_km(LAT[..., None], LON[..., None], lat[idx], lon[idx])
            ve = ((dist >= DIST_MIN_KM) & (dist <= DIST_MAX_KM)).any(axis=-1)
            lista.append((t[idx].mean(), ve))
    lista.sort(key=lambda x: x[0])
    return lista


def metricas(lista, forma):
    """Oportunidades por día y peor espera (horas) entre observaciones, por punto."""
    tiempos = np.array([p[0] for p in lista])
    vis = np.array([p[1] for p in lista])                # (pasadas, ny, nx)
    por_dia = vis.sum(axis=0) / (T_TOTAL / DIA)
    peor = np.zeros(forma)
    for iy in range(forma[0]):
        for ix in range(forma[1]):
            ts = tiempos[vis[:, iy, ix]]
            if len(ts) < 2:
                peor[iy, ix] = np.nan
                continue
            # Incluye la espera desde el inicio y hasta el final de la simulación
            gaps = np.diff(np.r_[0.0, ts, T_TOTAL])
            peor[iy, ix] = gaps.max() / 3600
    return por_dia, peor


def hora_solar_nodo(j2):
    """Hora solar local en cada cruce del ecuador hacia el norte (nodo ascendente).

    En el marco inercial, la hora solar local de un punto depende sólo de la
    diferencia entre su ascensión recta y la del Sol, que avanza 360° por año.
    En el nodo ascendente la ascensión recta del satélite es justamente Omega.
    """
    raan_dot = RAAN_DOT if j2 else 0.0
    k = np.arange(VUELTAS)
    t_nodo = k * (PERIODO if j2 else 2 * np.pi / N)
    raan = np.radians(-80.0) + raan_dot * t_nodo
    sol = np.radians(-80.0 - 90.0) + 2 * np.pi * t_nodo / ANIO   # arranca a las 18 h
    hora = (12 + np.degrees(raan - sol) / 15) % 24
    return t_nodo / DIA, hora


def hora_solar(t, lon):
    """Hora solar local del punto subsatelital.

    Ascensión recta del satélite = longitud terrestre + ángulo de rotación de la
    Tierra; la hora solar sale de la diferencia con la ascensión recta del Sol.
    """
    ar_sat = np.radians(lon) + OMEGA_E * t
    ar_sol = np.radians(-80.0 - 90.0) + 2 * np.pi * t / ANIO
    return (12 + np.degrees(ar_sat - ar_sol) / 15) % 24


def separacion_trazas():
    """Distancia entre el punto subsatelital con y sin J2 (SAOCOM 1A)."""
    t = np.arange(0, T_TOTAL, 60.0)
    la1, lo1 = propagar(t, 0.0, j2=True)
    la2, lo2 = propagar(t, 0.0, j2=False)
    return t / PERIODO, distancia_km(la1, lo1, la2, lo2)


def main():
    sudamerica = leer_poligonos("sudamerica.geojson")
    provincias = leer_poligonos("provincias_argentina.geojson")
    res = 0.25
    lons = np.arange(-74, -53 + res, res)
    lats = np.arange(-55.5, -21 + res, res)
    LON, LAT = np.meshgrid(lons, lats)
    dentro, por_prov = mascara_argentina(LON, LAT, provincias)

    datos = {}
    for nombre, j2 in CASOS.items():
        por_dia, peor = metricas(pasadas(j2, LON, LAT), LON.shape)
        datos[j2] = dict(nombre=nombre, por_dia=por_dia, peor=peor)
        print(f"{nombre}: {np.nanmean(np.where(dentro, por_dia, np.nan)):.2f} "
              f"oportunidades/día en promedio · peor espera media "
              f"{np.nanmean(np.where(dentro, peor, np.nan)):.1f} h")

    # ------------------------------------------- trazas del último día
    fig, axs = plt.subplots(1, 2, figsize=(11, 7), facecolor=FONDO)
    t = np.arange(T_TOTAL - DIA, T_TOTAL, 20.0)
    for ax, j2 in zip(axs, (True, False)):
        estilo(ax, xlim=(-80, -48), ylim=(-57, -18))
        dibujar_mapa(ax, sudamerica, provincias)
        for nombre_sat, d in SATELITES.items():
            lat, lon = propagar(t, d, j2=j2)
            lat_c, lon_c = lat.copy(), lon.copy()
            corte = (lon < -84) | (lon > -44) | np.r_[False, np.abs(np.diff(lon)) > 5]
            lat_c[corte] = np.nan
            lon_c[corte] = np.nan
            ax.plot(lon_c, lat_c, color=COLOR[j2], lw=1.6, alpha=0.9, zorder=4)
            # Etiqueta con la hora solar local donde la traza cruza los 35° S
            hora = hora_solar(t, lon)
            cruces = np.where((np.diff(np.sign(lat + 35)) != 0) & (lon[:-1] > -78)
                              & (lon[:-1] < -50))[0]
            for c in cruces:
                h = hora[c]
                ax.text(lon[c] + 0.6, -35, f"{int(h):02d}:{int(h % 1 * 60):02d}",
                        color="white", fontsize=8, zorder=6,
                        bbox=dict(boxstyle="round,pad=0.2", fc=FONDO, ec=COLOR[j2], lw=0.8))
        ax.axhline(-35, color="#8899aa", lw=0.5, ls=":", zorder=3)
        ax.set_title(datos[j2]["nombre"], color=COLOR[j2], fontsize=11)
    fig.suptitle(f"Pasadas sobre Argentina en el último día simulado (vuelta {VUELTAS}, día {T_TOTAL / DIA:.1f}) "
                 "(etiquetas: hora solar local a 35° S)", color="white", fontsize=12)
    fig.savefig(FIG / "j2_trazas_ultimo_dia.png", dpi=140, bbox_inches="tight",
                facecolor=FONDO)
    plt.close(fig)

    filas = []
    for nombre, m in por_prov.items():
        if m.sum() == 0:
            continue
        filas.append((nombre,
                      24 / datos[True]["por_dia"][m].mean(),
                      24 / datos[False]["por_dia"][m].mean(),
                      np.nanmax(datos[True]["peor"][m]),
                      np.nanmax(datos[False]["peor"][m])))
    filas.sort(key=lambda f: f[1])

    # ------------------------------------- hora solar y separación de trazas
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.6), facecolor=FONDO)
    ax = axs[0]
    ax.set_facecolor(FONDO)
    for j2 in (True, False):
        dias, hora = hora_solar_nodo(j2)
        ax.plot(dias, hora, color=COLOR[j2], lw=2.2, label=datos[j2]["nombre"])
    ax.set_xlabel("días", color="white")
    ax.set_ylabel("hora solar local al cruzar el ecuador", color="white")
    ax.set_title("Sin J2 la órbita deja de ser heliosincrónica", color="white", fontsize=11)
    ax.legend(facecolor=FONDO, edgecolor="#2b3d57", labelcolor="white", fontsize=8)
    ax2 = axs[1]
    ax2.set_facecolor(FONDO)
    vueltas, sep = separacion_trazas()
    ax2.plot(vueltas, sep, color="#e76f51", lw=1.2)
    ax2.set_xlabel("vueltas", color="white")
    ax2.set_ylabel("distancia entre ambos satélites simulados (km)", color="white")
    ax2.set_title("Cuánto se separa SAOCOM 1A con y sin J2", color="white", fontsize=11)
    for a in axs:
        a.tick_params(colors="#8899aa")
        a.grid(alpha=0.1)
        for s in a.spines.values():
            s.set_color("#2b3d57")
    fig.savefig(FIG / "j2_hora_y_separacion.png", dpi=140, bbox_inches="tight",
                facecolor=FONDO)
    plt.close(fig)

    _, h1 = hora_solar_nodo(True)
    _, h0 = hora_solar_nodo(False)
    print(f"\nHora del nodo ascendente: con J2 {h1[0]:.2f} → {h1[-1]:.2f} h · "
          f"sin J2 {h0[0]:.2f} → {h0[-1]:.2f} h")
    print(f"Separación de las trazas tras 1, 10, 100 y {VUELTAS} vueltas: "
          + ", ".join(f"{np.interp(v, vueltas, sep):.0f} km" for v in (1, 10, 100, VUELTAS - 1)))
    print("\nProvincia                 revisita con/sin J2 (h)   peor espera con/sin (h)")
    for f in filas:
        print(f"  {f[0]:<24s} {f[1]:6.1f} / {f[2]:5.1f}        {f[3]:6.1f} / {f[4]:5.1f}")


if __name__ == "__main__":
    main()
