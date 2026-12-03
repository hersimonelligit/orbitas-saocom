# ¿Cada cuánto mira SAOCOM a cada provincia?

Simulación de la constelación de satélites radar argentinos **SAOCOM 1A y 1B**: sus trazas sobre el terreno y cuántas oportunidades de observación tiene cada punto del país.

El propagador orbital está **escrito desde cero** con física (movimiento kepleriano con la perturbación J2 del achatamiento terrestre), sin librerías de astrodinámica.

![Trazas de SAOCOM 1A y 1B sobre Argentina](figuras/trazas.gif)

## Resultado

La Patagonia se observa bastante más seguido que el norte. Es una consecuencia directa de la geometría: las órbitas casi polares se juntan a medida que se acercan al polo, así que las pasadas se amontonan en el sur.

| Mapa de oportunidades por día | Revisita por provincia |
|---|---|
| ![Mapa](figuras/mapa_revisita.png) | ![Ranking](figuras/revisita_provincias.png) |

- **Tierra del Fuego** tiene una oportunidad de observación cada ~7 h; **Jujuy**, cada ~11 h.
- Las franjas del mapa no son ruido: son el **patrón de repetición de la órbita**. En el ciclo simulado (16 días), algunas longitudes quedan justo entre dos trazas y se ven menos.

## La física

**Órbita.** SAOCOM vuela en una órbita circular heliosincrónica a unos 620 km de altura, con inclinación de 97,89°. Los dos satélites comparten el mismo plano orbital y van desfasados medio giro.

**Perturbación J2.** La Tierra no es una esfera: el abultamiento ecuatorial hace girar lentamente el plano de la órbita. La deriva del nodo ascendente es

$$\dot\Omega = -\tfrac{3}{2}\, n\, J_2 \left(\tfrac{R_\oplus}{a}\right)^2 \cos i$$

y con estos parámetros da **≈ 0,99 °/día**, prácticamente lo que necesita una órbita heliosincrónica (0,9856 °/día, un giro por año). Es decir, el modelo reproduce por qué se elige justo esa inclinación.

**Del espacio al mapa.** La posición se calcula en un marco inercial y se rota con la Tierra (ω⊕ = 7,29·10⁻⁵ rad/s) para obtener latitud y longitud del punto bajo el satélite.

**Qué ve el radar.** Un radar de apertura sintética mira de costado, no hacia abajo. Se cuenta una oportunidad de observación cuando el nadir pasa a entre 200 y 650 km de un punto.

## ¿Y si la Tierra fuera una esfera perfecta?

`comparacion_j2.py` simula 200 vueltas (~13,5 días) con y sin la perturbación J2, para ver qué aporta el achatamiento terrestre.

**La cantidad de observaciones no cambia.** Los dos modelos dan 2,46 oportunidades por día en promedio, y la revisita por provincia difiere como mucho en 0,2 h. Cuántas veces se ve un lugar depende de la geometría de la órbita (altura, inclinación, ancho del barrido), no del achatamiento.

**Lo que cambia es cuándo y dónde.**

![Pasadas del último día con y sin J2](figuras/j2_trazas_ultimo_dia.png)

- **Hora del pasaje.** Sin J2 el plano orbital queda fijo en el espacio mientras la Tierra avanza alrededor del Sol. La hora solar del pasaje se atrasa ~4 minutos por día (0,9856°/día ÷ 15°/h). En 13,5 días ya pasa **53 minutos antes**, y en tres meses pasaría al mediodía en lugar del amanecer y el atardecer. Para un satélite que necesita iluminación constante en sus paneles y temperatura estable, eso cambia todo el diseño. Para eso sirve la órbita heliosincrónica: aprovecha J2 a favor.
- **Ubicación de las trazas.** J2 cambia el período nodal y hace girar el plano, así que las dos predicciones se separan **~50 km por vuelta**. A las 200 vueltas, el modelo sin J2 ubica al satélite a más de 10 000 km de donde realmente está. Ignorar el achatamiento no sirve para planificar adquisiciones ni siquiera a pocos días.

![Hora del pasaje y separación de las trazas](figuras/j2_hora_y_separacion.png)

## Supuestos y límites

- Los parámetros orbitales son aproximados y la fase inicial es arbitraria: el objetivo es la física y el patrón de revisita, no predecir pasadas reales. Para eso se usarían elementos orbitales (TLE) actualizados.
- Tierra esférica para la geometría del terreno, órbitas circulares y sin arrastre atmosférico.
- Se supone que el radar puede apuntar a ambos lados de la traza.

## Cómo correrlo

```bash
pip install -r requirements.txt
python orbitas.py
```

Tarda menos de un minuto y regenera todas las figuras en `figuras/`.

Para la comparación con y sin achatamiento terrestre:

```bash
python comparacion_j2.py
```

## Datos

Límites de países y provincias: [Natural Earth](https://www.naturalearthdata.com/) (dominio público).
