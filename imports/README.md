# Importaciones opcionales de Metricool / Meta Business Suite

Cada mes podés crear una subcarpeta `YYYY-MM` (por ejemplo `imports/2026-11/`) y dejar ahí cualquier CSV exportado de **Metricool** o **Meta Business Suite** para complementar lo que la API de Meta no entrega retroactivamente:

- **Historias de Instagram** (ranking mensual de historias, alcance, impresiones, tasa de finalización).
- **Evolución de seguidores** (cierre exacto de seguidores del mes si el corte se corre pasado los primeros días).
- **Demografía de Facebook** (país/ciudad, si la API de FB Page no expone el desglose).
- **Contenido de terceros / Reposts** (si llevan registro manual o CSV).

Los archivos en esta carpeta están excluidos de Git (`.gitignore`); al correr el extractor mensual, se consolidan en `data/months/YYYY-MM.json`.
