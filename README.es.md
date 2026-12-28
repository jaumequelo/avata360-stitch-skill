# DJI Avata 360: skill para unir las dos lentes sin que se note

**[Read me in English](README.md)**

Corrige la línea de "pegado" y la deformación que aparecen al unir las dos cámaras del **DJI Avata 360** (archivos `.OSV`) con herramientas genéricas. También saca planos estabilizados listos para Reels, Shorts o TikTok.

Puedes usarlo como skill de [Claude Code](https://code.claude.com/docs) ("hazme un Reel vertical con este vídeo 360") o como un programa normal de Python. No hay que instalar paquetes de Python, solo FFmpeg.

## Qué corrige

| Problema | Causa | Solución |
|---|---|---|
| Imagen estirada junto a la unión | La lente tiene 5 coeficientes de distorsión y muchas herramientas leen solo 4 | Lee el quinto (`k5`) del propio vídeo |
| Bordes dobles en la unión | La lente superior está inclinada más de 1° respecto a la inferior, y varía en cada vídeo | Mide y corrige la inclinación con tus propias imágenes |
| La unión cruza el horizonte | Las lentes se juntan a 90° | La unión pasa a 95°, normalmente en el cielo |
| Temblores y ondulaciones | Vibración y barrido del sensor | Usa los datos del giroscopio del dron línea a línea |
| Golpes y vaivenes que el giroscopio no ve | Viento, desplazamientos laterales, giros bruscos | Mide el movimiento sobrante y gira la cámara virtual dentro de la esfera 360, sin recortar |
| El motivo da un salto al volar rápido | El dron se inclina y el motivo cruza la unión | Baja la unión por debajo del motivo (86°) |

Medido en nuestros vídeos de prueba: no usar `k5` provocaba un error de escala del 21 % a 90° y del 37 % a 94°. Tras calibrar, el desajuste mediano entre lentes fue de unos 0,03–0,08°.

## Requisitos

- Archivos `.OSV` originales del dron (no los exportados desde DJI Studio)
- Python 3.9 o posterior
- [FFmpeg](https://ffmpeg.org/download.html) **7 o posterior y con OpenCL** (compruébalo: `ffmpeg -filters` debe mostrar `program_opencl` y `vidstabdetect`)
- Una tarjeta gráfica con OpenCL. Con NVIDIA va más rápido; con las demás se usa el procesador para leer y guardar el vídeo

Probado en Windows 11, Python 3.13, FFmpeg 9.1 y una GTX 1650 (4 GB), con vídeos de **un solo** dron. No está probado en macOS ni en Linux: se agradecen los comentarios.

## Instalación

### 1. FFmpeg (Windows)

```powershell
winget install Gyan.FFmpeg
```

### 2. La skill

Windows (PowerShell):

```powershell
git clone https://github.com/jaumequelo/avata360-stitch-skill.git
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force avata360-stitch-skill\avata360-union-lentes "$HOME\.claude\skills\"
```

macOS / Linux:

```bash
git clone https://github.com/jaumequelo/avata360-stitch-skill.git
mkdir -p ~/.claude/skills
cp -r avata360-stitch-skill/avata360-union-lentes ~/.claude/skills/
```

¿No tienes git? Pulsa **Code → Download ZIP** y copia la carpeta `avata360-union-lentes` dentro de `.claude/skills`, en tu carpeta de usuario.

Abre una sesión nueva de Claude Code y pide, por ejemplo:

> Usa la skill avata360-union-lentes para hacerme un vídeo vertical de 20 segundos con C:\videos\MI_VUELO.OSV

## Uso sin Claude

```bash
cd avata360-union-lentes/scripts
python osv360.py calibrar VIDEO.OSV
python osv360.py foto VIDEO.OSV 1500 120 -15 62 prueba.jpg
python osv360.py prueba VIDEO.OSV 1500 120 -15 62
python osv360.py vuelo ../../examples/plan.json salida.mp4
```

Los cuatro números son: fotograma, dirección en grados, inclinación (negativo mira hacia abajo) y campo de visión vertical.

### Plan de cámara

```json
{
  "video": "C:/videos/VIDEO.OSV",
  "inicio": 1000,
  "segundos": 7,
  "velocidad": [[0, 6], [2, 6], [3, 4], [7, 4]],
  "camara": [[1000, 8, -13, 56], [1500, -20, -20, 61], [1985, -44, -24, 64]],
  "inverso": false
}
```

- `velocidad`: `[segundo, fotogramas de origen por fotograma]`. `1` es tiempo real y `4`, cuatro veces más rápido. Los números enteros se ven más suaves.
- `camara`: `[fotograma de origen, dirección, inclinación, campo de visión]`. El movimiento entre puntos se suaviza. No saltes de 360 a 0: usa direcciones negativas.

### Opciones de estabilización

Todas opcionales, dentro del mismo plan:

- `"pasadas": 2`: número de correcciones. `0` usa solo el giroscopio y tarda unas tres veces menos, ideal para borradores.
- `"suavizado": 1.0`: segundos de suavizado. Más alto, la cámara flota más; más bajo, sigue más fielmente tu plan.
- `"foco": [[1000, 0.35, 0.15]]`: `[fotograma de origen, altura, semialtura]` de la zona que debe quedar quieta, en fracción del alto. Sobre el mar, apúntalo a la costa o al horizonte, porque las olas confunden la medida.
- `"union": [[1000, 95]]`: fija el ángulo de la unión. Normalmente es automático.
- `"evita": [[975, 1003]]`: fotogramas de origen que se saltan. Por defecto detecta y salta los destellos breves del sol en la lente cuando el vídeo va acelerado. Con `[]` se desactiva.

Cada pasada muestra el tirón que queda, en píxeles. También avisa si el dron da sacudidas fuertes en algún tramo: esos fotogramas salen movidos y conviene dejarlos fuera. Las velocidades superiores a 10x multiplican cualquier golpe.

El resultado sale en 1080×1920 a 30 fps, sin audio ni retoque de color.

## Problemas frecuentes

| Mensaje o síntoma | Qué hacer |
|---|---|
| `ffmpeg not found` | Instálalo, o pon en las variables `FF` y `FP` las rutas completas de `ffmpeg` y `ffprobe` |
| `No such filter: program_opencl` | Tu FFmpeg no tiene OpenCL: usa una versión "full" |
| `not enough texture` | El vídeo es casi todo cielo o mar. Se usa una alineación general; revisa el resultado |
| `prueba` da más de 3 px | Hay algo muy cerca del dron o hay que volver a calibrar |
| Sigue habiendo golpes | Pon `foco` en el motivo, sube `suavizado` a 1.5 o baja la velocidad |
| Se ve el dron | Cambia la dirección: su cuerpo tapa un lado |
| Problemas con NVIDIA | Define `OSV_HW=cpu` para usar el procesador |

## Límites

- Con objetos a pocos metros puede quedar un pequeño desajuste, porque las lentes están separadas.
- El tiempo del giroscopio y del sensor se midió en un solo dron. En otros debería ser parecido, pero no está comprobado.
- No admite protectores de lente, vídeo submarino ni otras cámaras 360.

## Créditos

La documentación de [OpenOSV](https://github.com/Kemerd/OpenOSV) (Apache-2.0) explica el modelo de lente de cinco coeficientes y el formato de los datos; es muy buena opción si usas Premiere o DaVinci Resolve. Este proyecto no contiene código de OpenOSV.

Proyecto no oficial, sin relación con DJI ni Anthropic. DJI y Avata son marcas de su propietario.

## Licencia

[MIT](LICENSE)
