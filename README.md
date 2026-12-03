# Fluid-Front Tracker

Script interactivo en Python para medir el avance y la velocidad de un frente de fluido a partir de un vídeo. Permite calibrar la escala usando una distancia de referencia conocida, marcar la posición del frente fotograma a fotograma y exportar los resultados en formato CSV y gráfica PNG.

El repositorio con todos los archivos también está disponible en ![github](https://github.com/JoseSB-nature/Practicas)

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

Ejecuta el script indicando la distancia de referencia en centímetros (por ejemplo, `24` cm):

```bash
python track_front.py --ref 24
```

También puedes pasar la ruta de un vídeo concreto (si no se indica, toma el primer vídeo de la carpeta actual):

```bash
python track_front.py video.mp4 --ref 24
```

### Controles
1. **Calibración:** haz clic en los dos extremos de la distancia de referencia sobre el primer fotograma.
2. **Navegación:** usa `a` / `d` (fotograma anterior / siguiente) o `w` / `s` (retroceder / avanzar 10 fotogramas) hasta el inicio del flujo.
3. **Seguimiento:** haz clic sobre la posición del frente en cada fotograma (avanza automáticamente al siguiente). Usa `z` para deshacer el último punto.
4. **Finalizar:** pulsa `q` o `Esc` para mostrar la gráfica de avance y velocidad y guardar `<video>_front.csv` y `<video>_front.png` junto al vídeo.
