from __future__ import annotations

import streamlit as st


LANGUAGE_OPTIONS = {"es": "Español", "en": "English"}
DEFAULT_LOCALE = "es"

TEXT = {
    # General
    "app_caption": {
        "es": "Análisis de ensayos de tensión a partir de los archivos TXT de las máquinas universales.",
        "en": "Tensile test analysis from universal testing machine TXT files.",
    },
    "language_label": {"es": "Idioma / Language", "en": "Language / Idioma"},
    "watermark_text": {"es": "No usar en informes", "en": "Do not use in reports"},
    "upload_label": {"es": "Carga los archivos TXT de tus probetas", "en": "Upload the TXT files of your specimens"},
    "stepped_warning": {
        "es": 'Curva escalonada en: {files}. La carga se exportó redondeada en pasos de {step} {unit}, que equivalen hasta al {percent} % de la carga máxima. Se recomienda suavizar la curva: active el interruptor para ver cómo debería quedar y revise «Cómo suavizar la curva en su informe».',
        "en": 'Stepped curve in: {files}. The load was exported rounded in steps of {step} {unit}, up to {percent} % of the maximum load. Smoothing the curve is recommended: turn on the switch to see how it should look and read “How to smooth the curve in your report”.',
    },
    "stepped_howto_title": {
        "es": "Cómo suavizar la curva en su informe",
        "en": "How to smooth the curve in your report",
    },
    "stepped_window_item": {
        "es": "- **{file}:** N ≈ {points} puntos (≈ {seconds} s de ensayo)",
        "en": "- **{file}:** N ≈ {points} points (≈ {seconds} s of test)",
    },
    "stepped_howto": {
        "es": (
            "**¿Por qué pasa?** La máquina guarda la carga redondeada: en kN con 3 decimales, el paso mínimo es 1 N. "
            "Si la carga máxima es de pocas decenas de newtons, cada paso es una parte visible de la curva y, cerca de "
            "cada cambio, la lectura salta entre dos niveles vecinos. Es un efecto de la exportación, no del material.\n\n"
            "**¿Qué hacer en su gráfica?** Suavice la carga antes de calcular el esfuerzo y graficar, con una ventana "
            "de unos dos escalones (N puntos):\n\n"
            "{windows}\n\n"
            "**Cómo hacerlo en Excel** (ejemplo con N = 101):\n\n"
            "1. Copie las columnas del archivo a Excel con la carga en la columna B: encabezado en la fila 1 y "
            "datos desde la fila 2.\n"
            "2. En la celda C52 escriba `=PROMEDIO(B2:B102)`: el promedio de las 50 filas anteriores, la fila "
            "actual y las 50 siguientes. Para otro N, tome (N − 1)/2 filas antes y después.\n"
            "3. Arrastre la fórmula hacia abajo hasta unas 50 filas antes de la caída de la rotura. En las primeras "
            "50 filas y desde ahí hasta el final, copie la carga medida sin promediar.\n"
            "4. Calcule el esfuerzo con la columna C (σ = F / A₀) y grafique con un gráfico de dispersión con "
            "líneas.\n\n"
            "No use la línea de tendencia «Media móvil» de Excel: promedia solo hacia atrás y desplaza la curva.\n\n"
            "**Cuidados:** compare la curva promediada con la medida para comprobar que la forma no cambió, e "
            "indique en el informe que la carga se suavizó con un promedio móvil centrado de N puntos.\n\n"
            "**Cómo evitarlo en próximos ensayos:** exporte la carga en N o con más decimales y, si es posible, use una "
            "celda de carga de menor capacidad para probetas tan blandas."
        ),
        "en": (
            "**Why does it happen?** The machine stores the load rounded: in kN with 3 decimals the smallest step is "
            "1 N. If the maximum load is a few tens of newtons, each step is a visible part of the curve and, near "
            "each change, the reading jumps between two neighbouring levels. It is an export effect, not a material "
            "property.\n\n"
            "**What to do in your chart?** Smooth the load before computing the stress and plotting, with a window "
            "of about two steps (N points):\n\n"
            "{windows}\n\n"
            "**How to do it in Excel** (example with N = 101):\n\n"
            "1. Copy the file columns into Excel with the load in column B: header in row 1 and data from row 2.\n"
            "2. In cell C52 type `=AVERAGE(B2:B102)`: the average of the 50 rows before, the current row and the "
            "50 rows after. For another N, take (N − 1)/2 rows before and after.\n"
            "3. Drag the formula down until about 50 rows before the fracture drop. In the first 50 rows and from "
            "there to the end, copy the measured load without averaging.\n"
            "4. Compute the stress with column C (σ = F / A₀) and plot it with a scatter chart with lines.\n\n"
            "Do not use Excel's “Moving average” trendline: it only averages backwards and shifts the curve.\n\n"
            "**Care:** compare the averaged curve with the measured one to check the shape did not change, and "
            "state in the report that the load was smoothed with an N-point centred moving average.\n\n"
            "**How to avoid it in future tests:** export the load in N or with more decimals and, if possible, use a "
            "lower-capacity load cell for such soft specimens."
        ),
    },
    "smooth_toggle": {"es": "Suavizar curvas escalonadas", "en": "Smooth stepped curves"},
    "smooth_help": {
        "es": "Ajuste local por mínimos cuadrados (Savitzky–Golay) sobre una ventana de unos dos escalones de "
        "carga. Elimina los escalones sin desplazar la curva; la caída final de la rotura se conserva como se midió.",
        "en": "Local least-squares fit (Savitzky–Golay) over a window of about two load steps. It removes the steps "
        "without shifting the curve; the final fracture drop is kept as measured.",
    },
    "smoothed_caption": {
        "es": "Curvas escalonadas suavizadas: todos los resultados se calculan con la curva suavizada. En «Procesar "
        "curvas» la curva medida se muestra en gris.",
        "en": "Stepped curves smoothed: all results are computed from the smoothed curve. In “Process curves” the "
        "measured curve is shown in grey.",
    },
    "curve_measured_raw": {"es": "Medida (sin suavizar)", "en": "Measured (not smoothed)"},
    "reset_uploads": {"es": "Reiniciar carga de archivos", "en": "Restart file upload"},
    "upload_empty": {
        "es": "Carga al menos un archivo TXT para empezar.",
        "en": "Upload at least one TXT file to start.",
    },
    "no_valid_files": {
        "es": "Ninguno de los archivos tiene un formato reconocido.",
        "en": "None of the files has a recognised format.",
    },
    "metadata_field": {"es": "Propiedad", "en": "Property"},
    "metadata_value": {"es": "Valor", "en": "Value"},
    "specimen": {"es": "Probeta", "en": "Specimen"},
    "tooltip_point": {"es": "Punto", "en": "Point"},
    "tab_specimens": {
        "es": '📐 Datos de las probetas',
        "en": '📐 Specimen data',
    },
    "tab_cleaning": {
        "es": '✂️ Procesar curvas (opcional)',
        "en": '✂️ Process curves (optional)',
    },
    "tab_results": {
        "es": '📈 Gráfica',
        "en": '📈 Chart',
    },
    # Step 1
    "step1_calculated": {"es": "Datos calculados", "en": "Calculated data"},
    "col_file": {"es": "Archivo", "en": "File"},
    "col_shape": {"es": "Tipo", "en": "Type"},
    "col_width": {"es": "b (mm)", "en": "b (mm)"},
    "col_thickness": {"es": "e (mm)", "en": "e (mm)"},
    "col_diameter": {"es": "d (mm)", "en": "d (mm)"},
    "col_inner_diameter": {"es": "dᵢ (mm)", "en": "dᵢ (mm)"},
    "col_gauge_length": {"es": "L₀ (mm)", "en": "L₀ (mm)"},
    "col_load_unit": {"es": "Unidad F", "en": "F unit"},
    "col_area": {"es": "A₀ (mm²)", "en": "A₀ (mm²)"},
    "col_max_elongation": {"es": "ΔL máx (mm)", "en": "Max ΔL (mm)"},
    "col_speed": {"es": "Velocidad (mm/min)", "en": "Speed (mm/min)"},
    "shape_flat": {"es": "Plana", "en": "Flat"},
    "shape_round": {"es": "Circular", "en": "Round"},
    "shape_tube": {"es": "Tubular", "en": "Tube"},
    "missing_inputs_warning": {
        "es": "{file}: faltan o no son válidos: {fields}.",
        "en": "{file}: missing or invalid: {fields}.",
    },
    # Step 2
    "step2_progress": {
        "es": '{ready} de {total} curvas procesadas',
        "en": '{ready} of {total} curves processed',
    },
    "suggested_zone": {"es": "Zona que parece recta", "en": "Zone that looks straight"},
    "review_chart_title": {"es": "Curva medida: carga vs elongación", "en": "Measured curve: load vs elongation"},
    "corrected_chart_title": {"es": "Curva corregida: esfuerzo vs deformación", "en": "Corrected curve: stress vs strain"},
    "reset_points": {"es": "Reiniciar puntos", "en": "Reset points"},
    "status_missing_data": {
        "es": 'Completa los datos de la probeta en la pestaña «Datos de las probetas».',
        "en": 'Complete the specimen data in the “Specimen data” tab.',
    },
    "status_invalid_points": {
        "es": "Con esos puntos no se obtiene una recta con pendiente positiva. Reinicia y elige otros.",
        "en": "Those points do not give a line with positive slope. Reset and pick others.",
    },
    "status_ready": {
        "es": 'Curva procesada. Ajuste lineal entre tus puntos: R² = {r2}.',
        "en": 'Curve processed. Linear fit between your points: R² = {r2}.',
    },
    # Properties and points
    "prop_elastic_modulus": {"es": "Módulo de elasticidad E", "en": "Elastic modulus E"},
    "prop_yield_stress": {"es": "Límite elástico Rp0,2", "en": "Yield strength Rp0.2"},
    "prop_ultimate_stress": {"es": "Resistencia máxima Rm", "en": "Tensile strength Rm"},
    "prop_maximum_strain": {"es": "Alargamiento a rotura A", "en": "Elongation at break A"},
    "prop_absorbed_energy": {"es": "Energía absorbida W", "en": "Absorbed energy W"},
    "point_yield": {"es": "Rp0,2", "en": "Rp0.2"},
    "point_ultimate": {"es": "Rm", "en": "Rm"},
    "point_fracture": {"es": "Rotura", "en": "Fracture"},
    # Axes
    "axis_Time": {"es": "Tiempo t", "en": "Time t"},
    "axis_Load": {"es": "Carga F", "en": "Load F"},
    "axis_Elong": {"es": "Elongación ΔL", "en": "Elongation ΔL"},
    "axis_Stress": {"es": "Esfuerzo σ", "en": "Stress σ"},
    "axis_Strain": {"es": "Deformación ε", "en": "Strain ε"},
    "axis_TrueStress": {"es": "Esfuerzo verdadero σᵥ", "en": "True stress σₜ"},
    "axis_TrueStrain": {"es": "Deformación verdadera εᵥ", "en": "True strain εₜ"},
    # Step 3
    "pending_specimens": {
        "es": 'No se pueden graficar porque faltan sus dimensiones: {files}.',
        "en": 'Cannot be plotted because their dimensions are missing: {files}.',
    },
    "no_ready_specimens": {
        "es": 'Completa las dimensiones de las probetas para ver la gráfica.',
        "en": 'Complete the specimen dimensions to see the chart.',
    },
    "results_header": {
        "es": 'Resultados por probeta',
        "en": 'Results per specimen',
    },
    "curves_header": {
        "es": 'Curvas',
        "en": 'Curves',
    },
    "preset_stress_strain": {"es": "Esfuerzo vs deformación", "en": "Stress vs strain"},
    "preset_load_elong": {"es": "Carga vs elongación", "en": "Load vs elongation"},
    "preset_true_stress_strain": {"es": "Esfuerzo y deformación verdaderos", "en": "True stress and strain"},
    "statistics_header": {"es": "Estadística", "en": "Statistics"},
    "stat_property": {"es": "Propiedad", "en": "Property"},
    "stat_mean": {"es": "Media", "en": "Mean"},
    "stat_std": {"es": "s", "en": "s"},
    "stat_min": {"es": "Mín", "en": "Min"},
    "stat_max": {"es": "Máx", "en": "Max"},
    "comparison_header": {"es": "Comparación entre materiales", "en": "Comparison between materials"},
    "mode_label": {"es": "¿Cómo son tus probetas?", "en": "What are your specimens?"},
    "mode_single": {"es": "Un material", "en": "One material"},
    "mode_multiple": {"es": "Varios materiales", "en": "Several materials"},
    "col_processed": {"es": "Procesada", "en": "Processed"},
    "curve_processed": {"es": "Procesada", "en": "Processed"},
    "curve_measured": {"es": "Sin procesar", "en": "Not processed"},
    "curve_state": {"es": "Curva", "en": "Curve"},
    "curves_single_title": {"es": "Probetas del material", "en": "Specimens of the material"},
    "curves_multiple_title": {"es": "Comparación de materiales", "en": "Comparison of materials"},
    "average_curve_title": {"es": "Curva promedio ± desviación estándar", "en": "Average curve ± standard deviation"},
}


def get_locale() -> str:
    locale = st.session_state.get("language", DEFAULT_LOCALE)
    return locale if locale in LANGUAGE_OPTIONS else DEFAULT_LOCALE


def t(key: str) -> str:
    entry = TEXT.get(key, {})
    return entry.get(get_locale(), entry.get(DEFAULT_LOCALE, key))


def format_calculated_value(value: float, decimals: int = 3) -> str:
    formatted = f"{value:.{decimals}f}"
    if get_locale() == "es":
        return formatted.replace(".", ",")
    return formatted
