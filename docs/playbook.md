# Playbook — Sistema NQ · ICT/SMC

> **Documento maestro destilado.** Consolida las cuatro fuentes teóricas del proyecto en un
> conjunto único de reglas operables. Es la fuente de verdad para (a) las sesiones de trading
> manual y (b) la Fase 2 del sistema algorítmico.
>
> **Versión:** 1.1 · 17-ago-2026
> **Estado:** base teórica cerrada · sesión y temporalidad de ejecución definidas ·
> parámetros numéricos pendientes de validación manual
>
> **Cambios v1.1:** resueltos §8.1 (sesión primaria = NY AM) y §8.2 (ejecución en LTF según mentoría).

---

## 0. Cómo usar este documento

Tres bloques distintos, no mezclarlos:

| Sección | Qué contiene | Estado |
|---|---|---|
| §1–§7 | Reglas y conceptos consolidados | Cerrado |
| §8 | Conflictos entre fuentes sin resolver | **Abierto — decidir** |
| §9 | Parámetros numéricos indefinidos | **Abierto — medir en manual** |
| §10 | Esquema del journal | Herramienta de captura |

Las secciones 8 y 9 son el propósito de las sesiones manuales. Cada línea ahí es una hipótesis
que la operativa real debe confirmar o descartar antes de codificarse.

### Jerarquía de fuentes

Cuando las fuentes discrepan, este es el orden de autoridad:

1. **`Mentorship.pdf`** (notas OneNote, ago-2026) — mentoría en curso. Es lo más reciente,
   lo más específico y lo que estás practicando ahora. **Manda.**
2. **`El_ADN_del_Trading_-_Fede_Esses`** — curso base completo. Contexto y profundidad conceptual.
3. **`trading_framework_completo.html`** — síntesis previa (teoría + plan). Buena estructura,
   pero algunas reglas quedaron desactualizadas frente a la mentoría.
4. **`teoria_trading.html`** / **`smc_ict_teoria.html`** — subconjuntos del anterior.

---

## 1. Premisas del framework

Todo lo operativo se deriva de tres ideas. Si una entrada no se explica por alguna de estas, no es
una entrada del sistema.

1. **El mercado no es aleatorio.** El precio se entrega algorítmicamente (IPDA). Busca liquidez,
   la recoge, y después se mueve en la dirección institucional.
2. **El retail es la liquidez.** Los stops del retail son el combustible que las instituciones
   necesitan para llenar órdenes grandes sin mover el precio en su contra.
3. **El ciclo AMD se repite en toda escala.** Acumulación → Manipulación → Distribución. Cambia
   la escala, no la lógica.

**Las 4 razones por las que se mueve el precio** (checklist mental de contexto):

- Generar liquidez (rangos, lateralizaciones)
- Rellenar ineficiencias (FVG)
- Balancear equilibrium (premium/discount)
- Buscar liquidez (el DOL)

Un trade A+ satisface las cuatro simultáneamente.

---

## 2. Bloque 1 — Bias y contexto (pre-mercado)

**Regla dura: sin bias claro, no hay trade.** El bias se define antes de la apertura.

### 2.1 Secuencia top-down

| TF | Qué se busca | Output |
|---|---|---|
| **Weekly** | Contexto macro, BSL/SSL mayores | Sesgo estructural |
| **Daily** | Último quiebre de estructura + dirección. Marcar **PDH / PDL**. ¿Cerró la vela anterior por encima del PDH o por debajo del PDL? FVGs sin llenar. | **Bias del día** |
| **4H** | *La temporalidad que manda.* Estructura + POI (FVG, OB, BB) | Zonas de reacción |
| **1H** | Información adicional, refinamiento de POI | Confirmación |
| **30m / 15m** | ITH / ITL, orderflow, estructura interna | Marco del trade |
| **LTF (3m–15s)** | Confirmación de entrada | Ejecución |

**Regla de jerarquía:** si Daily y Weekly discrepan, manda la mayor; el movimiento en la menor es
un retroceso. Todos los BOS en TF menores son retrocesos de la tendencia en TF mayores.

### 2.2 Métodos de determinación del bias

Se usan en conjunto, no aisladamente:

- **Estructura Daily/4H** — último BOS/CHoCH y su dirección.
- **PDH / PDL** — de cuál estamos más cerca define hacia dónde quiere expandirse la vela diaria.
  Escenario ideal alcista: tendencia alcista + toma del PDL → compra hacia el PDH.
- **Liquidez interna vs externa** — si venimos de entrar en liquidez interna (FVG en Daily), pronto
  iremos a barrer la externa (swing high/low relevante). El precio se mueve de externa a externa.
- **Premium / Discount** — descuento → sesgo alcista; premium → sesgo bajista.
- **NYMO (New York Midnight Open, 00:00 NY)** — punto de equilibrio diario. Confluencia, no gatillo.
  Alcista + precio por encima del NYMO = zona cara para comprar.

### 2.3 DOL — Draw on Liquidity

El **DOL es el target del día**: hacia dónde drena la liquidez. Se define en el pre-mercado.

Candidatos a DOL: PDH/PDL, máximo/mínimo de Londres, máximo/mínimo asiático, EQH/EQL, FVG sin
llenar en HTF, data highs/lows post-noticia.

> ⚠️ **Alerta:** cuando el DOL coincide con una zona de posible reacción contraria (un POI de HTF),
> salir antes. No esperar el toque exacto.

### 2.4 Trabajo con condiciones (cuando el bias está partido)

Si la dirección del día no es clara, no se fuerza — se define un árbol de condiciones antes de la
apertura:

1. Marcar el FVG cercano de HTF.
2. Marcar los puntos de BSL / SSL cercanos.
3. Plantear la condición según qué pase con ese FVG:
   - **Si se respeta** → operar hacia el BSL.
   - **Si se invalida** → operar hacia el SSL.

Este mecanismo es la base para automatizar el bias en Fase 2: convierte una decisión discrecional
en un árbol booleano.

---

## 3. Bloque 2 — Contexto de sesión

### 3.1 Ciclo AMD (Power of 3)

| Fase | Comportamiento | Acción |
|---|---|---|
| **Acumulación** | Rango estrecho. Se identifica por **cuerpos** de vela, no por mechas. | No operar. Marcar el rango. |
| **Manipulación** | Ruptura falsa. Barrida de stops con mecha en contra del bias real. | **Aquí se forma el setup.** No entrar hasta que complete. |
| **Distribución** | Movimiento real, con desplazamiento. | Es la única fase que paga. La entrada ya se tomó. |

### 3.2 Quarterly Theory

El mercado es fractal y se divide en cuartos. Dentro del día:

| Cuarto | Sesión | Horario (NY) |
|---|---|---|
| Q1 | Asia | 18:00 – 00:00 |
| Q2 | Londres | 00:00 – 06:00 |
| Q3 | NY AM | 06:00 – 12:00 |
| Q4 | NY PM | 12:00 – 18:00 |

Cada sesión se subdivide en cuartos de 90 minutos:

- **NY AM:** Q1 06:00–07:30 · Q2 07:30–09:00 · Q3 09:00–10:30 · Q4 10:30–12:00
- **Londres:** Q1 00:00–01:30 · Q2 01:30–03:00 · Q3 03:00–04:30 · Q4 04:30–06:00

**Secuencias esperadas dentro de una sesión:**
- Q1=Acumulación · Q2=Manipulación · Q3=Distribución · Q4=Continuación/retroceso
- o bien: Q1=Continuación · Q2=Acumulación · Q3=Manipulación · Q4=Distribución

**Regla del Q1:** si Q1 se expande, se espera que Q2 consolide. Si Q1 consolida, se espera que Q2 expanda.

**TRUE OPEN** = apertura del Q2 de la sesión (07:30 NY para AM, 13:30 para PM). Funciona como filtro:

- Solo ventas **por encima** del True Open.
- Solo compras **por debajo** del True Open.

### 3.3 Macros

Últimos 10 y primeros 10 minutos de ciertas horas. Se espera que el movimiento clave ocurra ahí:

| Macro | Horario (NY) | Naturaleza |
|---|---|---|
| Expansión | 09:50 – 10:10 | Desplazamiento hacia liquidez |
| Manipulación | 10:50 – 11:10 | Barrida |
| Expansión | 13:10 – 13:40 | Desplazamiento |
| Manipulación | 15:15 – 15:45 | Barrida |

No son gatillo de entrada. Son ventanas donde esperar que el movimiento se resuelva más rápido y limpio.

### 3.4 Kill zones — **NY AM es la sesión primaria** ✅

Decisión tomada. **Se opera NY AM. London no se opera** — se observa como contexto.

| Sesión | Horario (NY) | Rol |
|---|---|---|
| Asiática | 20:00 – 23:00 | Acumulación. Marcar BSL/SSL del rango. No operar. |
| London | 02:00 – 05:00 | **Contexto.** Marcar máximo y mínimo de Londres: son liquidez y candidatos a DOL para NY. No operar. |
| **NY AM KZ** ★ | **08:30 – 11:00** | **Única ventana operativa.** |

**Equivalencia horaria (Buenos Aires, UTC-3):**

| Período | NY AM KZ en hora argentina |
|---|---|
| Horario de verano NY (mar–nov) | **09:30 – 12:00 ART** |
| Horario de invierno NY (nov–mar) | **10:30 – 13:00 ART** |

> ⚠️ El sistema debe manejar el cambio de DST de EE.UU. Argentina no cambia de hora, así que la
> ventana se corre una hora dos veces al año. En Fase 2, todas las kill zones se definen en hora
> de Nueva York y se convierten, nunca al revés.

**Implicancia operativa del True Open:** el True Open de NY AM es a las **07:30 NY**, una hora
antes de que abra la ventana operativa. Hay que marcarlo igual — es filtro direccional (§3.2),
aunque no se opere en ese momento.

**Qué se pierde y qué se gana con esta decisión:** se resigna la ventana de London, que según el
framework aparecía en 3–4 de cada 5 días. A cambio, toda la operativa queda alineada con el
material de la mentoría — los tres modelos de entrada, True Manipulation y los macros están
construidos sobre NY AM — y el horario es compatible con una rutina normal en Buenos Aires.
Si el volumen de setups resulta insuficiente después de las sesiones manuales, London queda
como expansión posible, no como plan A.

### 3.5 Judas Swing

Movimiento falso en contra del bias real, dentro de la kill zone.

- **Día alcista:** el precio cae primero, barre SSL, luego sube con fuerza.
- **Día bajista:** el precio sube primero, barre BSL, luego cae con fuerza.

**Regla: no entrar durante el Judas Swing.** Esperar a que complete y a que haya confirmación.

---

## 4. Bloque 3 — Modelos de entrada

Los tres modelos describen **qué está haciendo el precio en la apertura de NY AM**. Definen la
narrativa; la confirmación de entrada es siempre la misma (§5).

### 4.1 OIM — Manipulación en apertura

El precio manipula un punto de interés en la apertura, **en contra del bias**, y luego busca el DOL.

- Se opera siempre a favor del bias, nunca de la manipulación.
- Suele dar el mejor R/R de los tres modelos.
- Requiere **True Manipulation** (§6.1) para calificar como A+.

### 4.2 Continuation — Expansión

No hay manipulación del PDA/FVG en contra del bias. El precio expande directamente hacia el DOL,
a favor del bias.

- Se busca que la expansión **no barra el DOL**, pero que deje un **FVG de 5m/15m**.
- La entrada se toma en el retest de ese FVG.

### 4.3 Retracement — Expansión con manipulación del DOL

Expansión muy fuerte por entrada masiva de dinero; el DOL termina barrido.

- Objetivo: detectar dónde podría frenarse el movimiento — típicamente un FVG en HTF.
- Confirmación con iFVG.
- Buscar un FVG de 5m/15m que oficie de **unfilled**.

### 4.4 Unfilled

Un FVG que **nunca fue testeado**, ni con cuerpo ni con mecha. Zonas de precio no visitadas → alta
probabilidad.

Contraste: cuando esas zonas sí fueron visitadas y respetadas, lo que se genera son **ITH/ITL**, que
para este modelo **no son de interés**.

---

## 5. Bloque 4 — Confirmación de entrada

> **La confirmación es idéntica para los tres modelos.** Lo que cambia es la narrativa previa.

### 5.1 iFVG — el gatillo

**FVG:** patrón de 3 velas donde la mecha de la vela 1 no se cruza con la mecha de la vela 3. El
hueco es el imbalance.

**iFVG:** el precio atraviesa el FVG en lugar de respetarlo. **El cuerpo de la vela debe cerrar**
por debajo de un FVG alcista o por encima de uno bajista. La zona invierte su rol.

**Reglas duras del iFVG:**

1. **Un solo FVG de camino al DOL.** Si hay dos FVG seguidos, subir de temporalidad hasta ver uno
   solo y claro. Dos FVG consecutivos invalidan el análisis.
2. **Esperar el cierre de vela** en la temporalidad del FVG. Prohibido tomar un cierre de 3m bajo
   un FVG de 5m.
3. Se lee como declaración de intención: si el precio respetó un FVG en 15m y luego invalida uno en
   1m, el precio está declarando que sigue en el sentido del FVG de mayor TF.

### 5.2 Highest Inversion Leg — **temporalidades definidas** ✅

Decisión tomada: **la ejecución sigue el criterio de la mentoría, no el del framework HTML.**

Temporalidades de confirmación: **3m · 2m · 1m · 30s · 15s.**

Si hay iFVG en más de una de ellas, **vale el de mayor temporalidad**.

> Ejemplo: iFVG en 1m y también en 3m → la entrada válida es la de 3m.

**Consecuencias que hay que tener presentes:**

- El **backtest necesita datos de 15 segundos**, no de 5 minutos. Eso cambia el volumen de datos
  a descargar y almacenar en TimescaleDB por un factor grande. Revisar si el `ib_downloader`
  soporta esa granularidad y qué histórico hay disponible.
- **TradingView tiene límites de temporalidad según plan.** Verificar que el plan actual permita
  gráficos de 15s y 30s, y que las alertas disparen con esa resolución.
- La latencia del puente **PickMyTrade** pasa a ser crítica. En un gatillo de 15s, un retraso de
  pocos segundos cambia el precio de entrada de forma material.
- El SL estructural en LTF es más ajustado → más contratos para el mismo 0.5% de riesgo → mayor
  sensibilidad al slippage y a las comisiones.

### 5.3 CISD — Change in State of Delivery

Confirmación temprana de un MSS. Se usa cuando **no hay iFVG** en 30s/1m.

- Se toma la **apertura de la vela** del order block, no la última vela previa al quiebre.
- Requiere velas consecutivas que dejen una narrativa clara.
- El cuerpo debe cerrar por encima/debajo de esa vela.

### 5.4 Escalado tipo HFT (opcional, solo en A+)

- Primera entrada con **0.5%** al ver el iFVG.
- Segunda entrada con el **0.5%** restante al ver el MSS o un retroceso a FVG respetado.
- Ambos SL se mueven juntos → si el trade falla, la pérdida total es **menor al 1%**.

---

## 6. Bloque 5 — Confluencias

### 6.1 SMT / True Manipulation

**SMT:** divergencia entre activos correlacionados. Uno barre una zona de liquidez y el otro no.
Par estándar para este sistema: **NQ / ES**.

**True Manipulation** (regla de la mentoría): ocurre cuando **ambos activos manipulan un punto
relevante** — un PD array o un FVG en HTF.

- Si hay manipulación a un FVG de 15m en ES y también en NQ → válido.
- Si NQ tiene un FVG en zona de descuento de mayor TF, se espera la manipulación de ES y se
  confirma con ES.
- **Si no hay manipulación de ES en HTF, no hay True Manipulation, y el trade no es A+.**

### 6.2 Order Blocks

Última vela contraria antes de un movimiento impulsivo. Un OB de alta calidad requiere las 4 reglas:

1. **Sweep de liquidez** previo
2. **BOS / CHoCH** posterior
3. **Inducement** (liquidez previa antes de volver al OB)
4. **FVG** en el movimiento posterior

**Mitigación:** un OB usado queda invalidado. Solo se buscan OB sin mitigar.

**Extremo vs Decisional:** extremo = última vela contraria previa a todo el cambio de tendencia.
Decisional = última vela previa al BOS.

### 6.3 Breaker Block

OB que el precio rompió en lugar de respetar → invierte su rol. Es al OB lo que el iFVG es al FVG.

**Unicorn model:** BB alineado con un FVG. Entrada de alta claridad.

### 6.4 Premium / Discount y OTE

- Descuento = zona barata → compras. Premium = zona cara → ventas.
- Se traza de swing high a swing low. Aplicar principalmente en **4H y 15m**.
- **OTE:** retroceso de Fibonacci 62–79% (nivel fino: 70.5%). Buscar OB o FVG *dentro* del OTE.

### 6.5 Turtle Soup

Vender por encima de old highs, comprar por debajo de old lows. Modelo de **liquidez interna →
liquidez externa**.

- Solo existe si hay un área de liquidez externa definida.
- Reconocer el modelo en pre-market, bajar a LTF, combinar con un key level (BB/OB/FVG/OTE).
- Variante preferida: tras un MSS en LTF, el precio reacciona a un FVG pero no logra desplazarse
  bajo el último mínimo → se toma ese máximo → iFVG → entrada.

### 6.6 Data Highs / Data Lows

Tras una noticia de carpeta roja (CPI, PPI, FOMC, NFP), las mechas gigantes que deja la vela son
zonas de liquidez clave. Si el bias es bajista y ya se barrió el Data High con el Data Low intacto,
ese Data Low es el próximo objetivo.

### 6.7 Jerarquía de PD Arrays

De mayor a menor probabilidad: **iFVG post-barrida > OTE > FVG (primero del desplazamiento) >
Order Block > Breaker Block.**

---

## 7. Bloque 6 — Gestión de riesgo

### 7.1 Reglas numéricas (autoridad: roadmap de la mentoría)

| Regla | Valor |
|---|---|
| Riesgo por trade | **0.5%** |
| Pérdida máxima diaria | **1%** |
| Máximo de trades por día | **2** |
| Criterio de salida | **1 trade ganador → se cierra el día** |
| R/R mínimo | **1:1** |
| R/R objetivo | **1:1.5 – 1:2** |
| Calidad mínima | **Solo setups A+** |

Con 0.5% por trade y 1% diario, hacen falta ~16–20 días perdedores consecutivos para alcanzar el
drawdown máximo típico de una prop firm (~10%). Ese margen es el que elimina la presión de
"necesito ganar hoy".

**Matemática del R/R:** a 1:1 se necesita >50% de win rate para ser rentable. A 1:2, alcanza con 34%.

### 7.2 Colocación de SL / BE / TP

- **SL** → donde el trade se invalida:
  - por encima/debajo del último swing high/low
  - por encima/debajo del FVG auspiciado
  - por encima/debajo del order block
  - alternativa si el R/R es malo: por debajo de la vela que creó el iFVG
- **BE** → en la ruptura de ITL / ITH
- **TP** → el DOL, pero dependiendo del contexto. Preferentemente EQH/EQL o BSL/SSL

**Órdenes:** siempre a mercado. En futuros, el precio de ejecución es el elegido.

**Valor del punto NQ:** $20 USD/punto (contrato full). Position sizing = riesgo en $ ÷ (SL en puntos × $20).

### 7.3 Reglas de no-operar

- Sin bias claro en TF alto
- Durante el Judas Swing, antes de que complete
- Si el R/R no da matemáticamente
- Después de una pérdida, agregando posición (revenge trading)
- Superando el 1% diario, bajo ninguna circunstancia
- Después de 1 trade ganador
- **En rango / lateralización** — es el peor momento y el más riesgoso. Esperar a que se tome
  liquidez externa
- Si el setup aparece fuera de la kill zone

### 7.4 Restricciones de Apex (capa externa, no negociable)

| Regla | Implicación en el sistema |
|---|---|
| Trailing max drawdown | Se modela como límite dinámico, no fijo |
| Regla de consistencia 30% | Ningún día puede aportar >30% del profit total al momento del retiro |
| Sin swing trading | Todas las posiciones cierran en sesión |
| Sin hedging entre cuentas | Todas las cuentas replican la misma dirección |

---

## 8. Conflictos entre fuentes — **decidir**

### ✅ Resueltos (17-ago-2026)

| # | Conflicto | Decisión | Dónde vive ahora |
|---|---|---|---|
| 8.1 | London vs NY AM | **NY AM**, 08:30–11:00 NY. London es contexto, no se opera. | §3.4 |
| 8.2 | Temporalidad de ejecución | **Criterio mentoría:** 3m/2m/1m/30s/15s con Highest Inversion Leg. | §5.2 |

### 8.3 Cantidad de trades por día

- Curso Fede: **máximo 1 trade/día**, no más de 1.5% de riesgo diario.
- HTML: máximo 2 pérdidas/día, 1 ganador → salir, 1% diario.
- Mentoría: **máximo 2 trades/día**, pérdida máxima 1%.

Adoptado: la versión de la mentoría. Documentado acá para que no se reintroduzca la ambigüedad.

### 8.4 Horario de la sesión asiática

`teoria_trading.html` dice 22:00–03:00 EST; `trading_framework_completo.html` dice 20:00–23:00 EST.
Inconsistencia interna. Definir el rango canónico antes de codificar el marcado del rango asiático.

### 8.5 Rol del MSS

El curso dice que con un iFVG ya es suficiente y que esperar el MSS hace perder entradas. El
framework HTML pone el MSS como paso obligatorio previo a la entrada. La mentoría sugiere el iFVG
como gatillo y el CISD como sustituto cuando no hay iFVG.

**A medir:** cuántos setups se pierden por esperar el MSS vs cuántas pérdidas se evitan.

---

## 9. Parámetros sin definir — **medir en manual**

Ninguno de estos existe como número en las fuentes. Cada uno bloquea un detector de la Fase 2.

### 9.1 Detección de estructura
- ¿Cuántas velas a cada lado definen un swing point válido?
- ¿Qué diferencia porcentual/en puntos hace que dos máximos sean "iguales" (EQH/EQL)?
- ¿Mínimo de barras entre dos equal highs para que cuenten como pool?
- ¿Qué magnitud de desplazamiento califica como "displacement" y no como ruido?

### 9.2 FVG / iFVG
- ¿Tamaño mínimo de un FVG en puntos de NQ para ser considerado?
- ¿Cuántas barras puede permanecer abierto un FVG antes de descartarse por antigüedad?
- La regla de "un solo FVG de camino al DOL": ¿en qué temporalidad se cuenta?

### 9.3 Sesión y timing
*(la ventana quedó definida en §3.4 — lo que sigue son los detalles dentro de esa ventana)*
- ¿Se opera todo el bloque 08:30–11:00, o solo alrededor de los macros (09:50–10:10 / 10:50–11:10)?
- Si a las 11:00 no apareció setup, ¿se cierra el día o se evalúa NY PM?
- ¿Se opera viernes? (Fede lo excluye del ciclo de cuartos)
- ¿Se opera en días de noticias de carpeta roja, o se espera al Data High/Low?
- ¿Cuánto contexto de London hay que marcar antes de la apertura, y a qué hora se hace ese trabajo?

### 9.4 Gestión de la posición abierta
- ¿Se mueve a BE? ¿En la ruptura de ITL/ITH exactamente, o con margen?
- ¿Parcial en 1:1 y dejar correr el resto, o todo al TP?
- ¿Se usa el escalado HFT (0.5% + 0.5%) desde el arranque o solo cuando haya estadística?

### 9.5 Calificación de setups
- Definir la rúbrica **A+ / A / B+ / B** con criterios binarios. ¿Cuántas confluencias hacen un A+?
- Si la regla es "solo A+", esta definición es el filtro más importante del sistema entero.

---

## 10. Esquema del journal

> Este es el puente entre el trading manual y el sistema. Cada campo existe para responder una
> pregunta de §8 o §9. **Registrar también los días sin operar** — la ausencia de setup es un dato.

### Contexto (pre-mercado)
| Campo | Tipo |
|---|---|
| Fecha · Día de la semana · Cuarto (Q1–Q4) | — |
| Bias Daily | alcista / bajista / neutro |
| Base del bias | estructura / PDH-PDL / liq. interna-externa / premium-discount |
| Estructura 4H | alcista / bajista / rango |
| PDH · PDL | precio |
| DOL identificado | precio + tipo |
| POI de HTF marcados | lista |
| Bias partido → condiciones planteadas | texto |
| Noticias de carpeta roja | sí/no + cuál |

### Setup
| Campo | Tipo |
|---|---|
| Cuarto de sesión (NY AM) | Q1 / Q2 / Q3 / Q4 |
| ¿Dentro de macro? | 09:50–10:10 / 10:50–11:10 / no |
| Contexto de London | qué barrió / máx / mín |
| Modelo | OIM / Continuation / Retracement / ninguno |
| ¿Hubo barrida de liquidez? | sí/no + qué barrió |
| ¿True Manipulation (ES confirmó)? | sí/no |
| ¿SMT? | sí/no |
| ¿Precio respecto al True Open? | encima / debajo |
| Gatillo | iFVG / CISD / MSS |
| **TF del gatillo** | 15s / 30s / 1m / 2m / 3m / 5m |
| ¿Highest Inversion Leg aplicado? | sí/no |
| Nº de FVG de camino al DOL | entero |
| Calificación | A+ / A / B+ / B |

### Ejecución
| Campo | Tipo |
|---|---|
| Entrada · SL · TP | precio |
| SL en puntos | número |
| R/R planificado | ratio |
| Contratos | entero |
| ¿Escalado HFT? | sí/no |
| ¿Movido a BE? ¿Cuándo? | — |
| Resultado | R obtenido |
| MAE / MFE | puntos |

### Revisión
| Campo | Tipo |
|---|---|
| ¿Se cumplió el plan? | sí/no |
| Si no: qué regla se rompió | texto |
| Emoción dominante | miedo / FOMO / exceso de confianza / venganza / aburrimiento / neutro |
| Qué se aprendió | texto |
| Screenshot | ruta |

**Métrica de disciplina:** % de trades tomados que cumplieron el plan. Es más importante que el
win rate en esta etapa — un sistema mal ejecutado no genera datos válidos para codificar.

---

## 11. Flujo consolidado (referencia rápida)

```
PRE-MERCADO
  Weekly/Daily → estructura, PDH/PDL, liquidez interna vs externa
  4H/1H        → POI (FVG, OB, BB), premium/discount
  ↓
  BIAS DEL DÍA  [si no hay bias claro → plantear condiciones]
  DOL del día definido
  ↓
SESIÓN — NY AM (08:30–11:00 NY)
  Marcar rango asiático + máx/mín de London (contexto, no se opera)
  True Open 07:30 NY marcado         → filtro direccional
  ¿Dentro de la kill zone?           → si no: no operar
  ¿Q1 expandió o consolidó?          → expectativa para Q2
  ¿Precio por encima/debajo del True Open?
  ↓
  IDENTIFICAR MODELO
    OIM (manipula en contra del bias)
    Continuation (expande a favor, deja FVG 5m/15m)
    Retracement (barre el DOL, buscar unfilled)
  ↓
  ¿True Manipulation en ES?          → si no: no es A+
  ¿SMT NQ/ES?                        → confluencia
  ↓
CONFIRMACIÓN (LTF 3m→15s)
  iFVG con cierre de cuerpo
  Highest Inversion Leg → vale el de mayor TF
  [si no hay iFVG → CISD]
  ¿Un solo FVG de camino al DOL?     → si hay 2: subir de TF
  ↓
VALIDACIÓN
  SL estructural · TP en DOL · R/R ≥ 1:1
  Riesgo 0.5% · ¿queda margen en el 1% diario?
  ¿Trailing drawdown de Apex lo permite?
  ↓
ENTRADA (orden a mercado)
  ↓
GESTIÓN
  BE en ruptura de ITL/ITH
  Salida en DOL, o antes si el DOL coincide con POI contrario
  1 ganador → cerrar el día
```

---

## 12. Glosario

**Estructura** · BOS (Break of Structure, continuación) · CHoCH (Change of Character, aviso de
reversión) · MSS (Market Structure Shift, CHoCH confirmado por BOS) · ITH/ITL (Internal Top/Low,
máximos y mínimos dentro del movimiento principal)

**Liquidez** · BSL / SSL (Buy/Sell Side Liquidity) · EQH / EQL (Equal Highs/Lows) · Inducement
(liquidez menor creada para atraer al retail antes del movimiento real) · LRLR (acumulación de
swing points — *pendiente de profundizar*) · DOL (Draw on Liquidity, el target) · Sweep (barrida)

**Zonas** · FVG (Fair Value Gap) · iFVG (Inverse FVG) · OB (Order Block) · BB (Breaker Block) ·
OTE (Optimal Trade Entry, 62–79% Fib) · PD Array (Premium/Discount Array) · Unfilled (FVG nunca
testeado)

**Timing** · AMD / PO3 (Acumulación-Manipulación-Distribución) · Kill Zone · Judas Swing · True Open
(apertura del Q2 de sesión) · NYMO (New York Midnight Open) · Macro · IPDA (algoritmo institucional)

**Confirmación** · SMT (divergencia entre correlacionados) · True Manipulation (ambos activos
manipulan el mismo PDA) · CISD (Change in State of Delivery) · Highest Inversion Leg (vale el iFVG
de mayor TF)

**Referencias** · PDH / PDL (Previous Day High/Low) · Data High/Low (mechas post-noticia) ·
MMXM (Market Maker Buy/Sell Model)

---

## 13. Conceptos marcados para profundizar

Vienen señalados como incompletos en las notas de la mentoría:

- **LRLR** — acumulación de swing points
- **Liquidez interna vs externa** — criterio operativo de separación
- **CISD** — la definición quedó poco clara
- **Order blocks** — el rol del OB entre dos velas de tendencia contraria
- **Highest Inversion Leg** — casos límite
- **Rango horario** — cuadro comparativo de sesiones pendiente

---

*Próxima revisión: al cierre del primer bloque de sesiones manuales. Toda regla de §8 y §9 que
quede resuelta debe subir a la sección correspondiente y anotarse con la evidencia que la respalda.*
