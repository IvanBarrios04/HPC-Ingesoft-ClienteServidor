# Bitácora de uso de IA

Registrar CADA prompt. Lo que más puntúa es la columna "Problema detectado" y "Mi corrección".

## Entrada #1
- **Fecha:**
- **Herramienta/modelo:**
- **Prompt:**
  ```
  (pega aquí el prompt exacto)
  ```
- **Resumen de la respuesta de la IA:**
- **Problema detectado (arquitectura / SOLID / patrón):**
  <!-- Ej: la IA puso `if ext == ".csv"` dentro de Pipeline.run -->
- **Por qué es un problema (principio o regla del estilo violada):**
- **Mi corrección (antes → después, con fragmento de código o commit):**
- **Commit:**

---
## Checklist de errores típicos a buscar
- [ ] Filtros que abren archivos o conocen otros filtros
- [ ] `if/elif` por tipo de archivo o de filtro en el motor
- [ ] `Pipeline` con demasiadas responsabilidades (leer, limpiar, exportar, loguear)
- [ ] Filtros que devuelven tipos distintos (rompe LSP)
- [ ] Patrón forzado o con estructura interna incorrecta
- [ ] Dependencia directa a clases concretas en vez de abstracciones (DIP)
