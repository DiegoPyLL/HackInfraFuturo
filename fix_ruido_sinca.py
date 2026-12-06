with open(r'C:\Users\Marbeck-Two\Desktop\Proyectos\HackInfraFuturo-revision\hif\zona\herramientas.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the _ruido function and add SINCA integration at the start
old = '''def _ruido(comuna: str, lente: str, slug: str, fecha: str,
             lat: float | None = None, lon: float | None = None) -> dict[str, Any]:
    """Niveles de ruido ambiental: mock para demo + endpoint IoT para sensores reales.
    
    Normativas de referencia:
    - DS 38/2011 (MMA): límites de emisión de ruido (55 dBA día / 45 dBA noche zona residencial)
    - DS 40/2016 (MMA): norma de emisión para fuentes fijas industriales
    - OGUC Art. 4.1.10: aislamiento acústico en edificación
    """
    # 1. Intentar leer sensores IoT reales (endpoint /api/ruido/sensores)
    sensores_iot = _leer_ruido_iot(lat, lon) if lat is not None and lon is not None else None'''

new = '''def _ruido(comuna: str, lente: str, slug: str, fecha: str,
             lat: float | None = None, lon: float | None = None) -> dict[str, Any]:
    """Niveles de ruido ambiental: SINCA real > IoT > mock para demo.
    
    Normativas de referencia:
    - DS 38/2011 (MMA): límites de emisión de ruido (55 dBA día / 45 dBA noche zona residencial)
    - DS 40/2016 (MMA): norma de emisión para fuentes fijas industriales
    - OGUC Art. 4.1.10: aislamiento acústico en edificación
    """
    # 0. Intentar SINCA real vía Firecrawl (solo si hay key y coords)
    sinca_data = None
    if config.value("FIRECRAWL_API_KEY") and lat is not None and lon is not None:
        try:
            from hif.services.sinca import obtener_ruido_sinca
            import asyncio
            sinca_data = asyncio.run(obtener_ruido_sinca(comuna, lat, lon, 24))
        except Exception as e:
            # Log pero no fallar: cae a IoT/mock
            print(f"[SINCA] Falló: {e}")
    
    # 1. Intentar leer sensores IoT reales (endpoint /api/ruido/sensores)
    sensores_iot = _leer_ruido_iot(lat, lon) if lat is not None and lon is not None else None'''

if old in content:
    content = content.replace(old, new)
    print("Step 1: Added SINCA call at start")
else:
    print("Step 1: Pattern not found")
    idx = content.find('def _ruido')
    if idx >= 0:
        print(repr(content[idx:idx+200]))

# Now update the logic to use SINCA data when available
old2 = '''    mock = mock_por_lente.get(lente, mock_por_lente["ciudad"])
    dBA_dia = mock["dBA_dia"]
    dBA_noche = mock["dBA_noche"]
    
    # 3. Si hay datos IoT, usarlos y mezclar con mock
    if sensores_iot and sensores_iot.get("estaciones", 0) > 0:'''

new2 = '''    # Si hay datos SINCA reales, usarlos (tienen precedencia sobre IoT y mock)
    if sinca_data and "error" not in sinca_data and sinca_data.get("dBA_dia_promedio") is not None:
        dBA_dia = sinca_data["dBA_dia_promedio"]
        dBA_noche = sinca_data["dBA_noche_promedio"]
        fuente = f"SINCA MMA · {sinca_data['estacion']['nombre']} (a {sinca_data['estacion']['distancia_km']} km)"
        certeza = "oficial"
        nota = f"Datos reales SINCA: {sinca_data['lecturas_totales']} lecturas {sinca_data['rango']}. Última: {sinca_data['ultima_lectura']}"
        # Sensores para el mapa
        sensores_extra = [{
            "id": f"sinca_{sinca_data['estacion']['codigo']}", 
            "lat": lat, "lon": lon, "tipo": lente,
            "dBA_dia": dBA_dia, "dBA_noche": dBA_noche,
            "ultima_lectura": sinca_data['ultima_lectura'], "fuente": "sinca"
        }]
        estaciones_total = 1
    else:
        mock = mock_por_lente.get(lente, mock_por_lente["ciudad"])
        dBA_dia = mock["dBA_dia"]
        dBA_noche = mock["dBA_noche"]
        
        # 3. Si hay datos IoT, usarlos y mezclar con mock
        if sensores_iot and sensores_iot.get("estaciones", 0) > 0:'''

if old2 in content:
    content = content.replace(old2, new2)
    print("Step 2: Added SINCA precedence logic")
else:
    print("Step 2: Pattern not found")
    idx = content.find('mock = mock_por_lente.get')
    if idx >= 0:
        print(repr(content[idx:idx+200]))

# Also need to remove the old sensores_extra building code that comes after the if/else
# and handle the case where SINCA was used (skip the old sensores_extra logic)
old3 = '''    else:
        # Mock sensors para el mapa (centro de la comuna ± pequeño offset)
        import random
        random.seed(hash(comuna) % 1000)
        for i in range(mock["estaciones"]):
            sensores_extra.append({
                "id": f"mock_{comuna}_{i}", "lat": lat + random.uniform(-0.02, 0.02) if lat else None,
                "lon": lon + random.uniform(-0.02, 0.02) if lon else None, "tipo": lente,
                "dBA_dia": dBA_dia + random.uniform(-3, 3), "dBA_noche": dBA_noche + random.uniform(-3, 3),
                "ultima_lectura": fecha, "fuente": "mock"
            })
    
    return _celda("ruido", "Nivel de ruido ambiental (dBA)", valor,'''

new3 = '''    else:
        # Mock sensors para el mapa (centro de la comuna ± pequeño offset)
        import random
        random.seed(hash(comuna) % 1000)
        for i in range(mock["estaciones"]):
            sensores_extra.append({
                "id": f"mock_{comuna}_{i}", "lat": lat + random.uniform(-0.02, 0.02) if lat else None,
                "lon": lon + random.uniform(-0.02, 0.02) if lon else None, "tipo": lente,
                "dBA_dia": dBA_dia + random.uniform(-3, 3), "dBA_noche": dBA_noche + random.uniform(-3, 3),
                "ultima_lectura": fecha, "fuente": "mock"
            })
        estaciones_total = mock["estaciones"] + (sensores_iot.get("estaciones", 0) if sensores_iot else 0)
    
    # Si SINCA se usó, sensores_extra y estaciones_total ya están definidos
    if sinca_data and "error" not in sinca_data and sinca_data.get("dBA_dia_promedio") is not None:
        # sensores_extra y estaciones_total ya definidos arriba
        pass
    
    return _celda("ruido", "Nivel de ruido ambiental (dBA)", valor,'''

if old3 in content:
    content = content.replace(old3, new3)
    print("Step 3: Updated sensores_extra logic")
else:
    print("Step 3: Pattern not found")
    idx = content.find('Mock sensors para el mapa')
    if idx >= 0:
        print(repr(content[idx:idx+300]))

# Also need to update the extra dict in the return to use estaciones_total
old4 = '''                   extra={"sensores": sensores_extra, "dBA_dia_promedio": dBA_dia, "dBA_noche_promedio": dBA_noche,
                          "estaciones": mock["estaciones"] + (sensores_iot.get("estaciones", 0) if sensores_iot else 0),
                          "supera_norma_dia": supera_dia, "supera_norma_noche": supera_noche})'''

new4 = '''                   extra={"sensores": sensores_extra, "dBA_dia_promedio": dBA_dia, "dBA_noche_promedio": dBA_noche,
                          "estaciones": estaciones_total,
                          "supera_norma_dia": supera_dia, "supera_norma_noche": supera_noche})'''

if old4 in content:
    content = content.replace(old4, new4)
    print("Step 4: Updated extra dict")
else:
    print("Step 4: Pattern not found")

with open(r'C:\Users\Marbeck-Two\Desktop\Proyectos\HackInfraFuturo-revision\hif\zona\herramientas.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Done!")