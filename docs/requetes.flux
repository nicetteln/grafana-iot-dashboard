// ============================================================================
// Requetes Flux du projet Alerte Feux de Foret (Membre D - Malak)
// ============================================================================

// 1. Derniere valeur par station (Jauges et Carte Geomap)
from(bucket: "forest")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "station_data")
  |> last()

// 2. Serie temporelle des 6 dernieres heures (Courbes temperature / humidite)
from(bucket: "forest")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "station_data" and (r._field == "temperature" or r._field == "humidity"))
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)

// 3. Dernier statut par station (online / offline)
from(bucket: "forest")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "station_status" and r._field == "status")
  |> last()

// 4. Nombre de stations actuellement en ligne
from(bucket: "forest")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "station_status" and r._field == "status")
  |> last()
  |> filter(fn: (r) => r._value == "online")
  |> count()

// 5. Indice de risque d'incendie (0 a 100)
// Formule : 100 * (0.40 * T_norm + 0.35 * H_norm + 0.25 * V_norm)
clamp01 = (x) => if x < 0.0 then 0.0 else if x > 1.0 then 1.0 else x

from(bucket: "forest")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "station_data")
  |> filter(fn: (r) => r._field == "temperature" or r._field == "humidity" or r._field == "wind")
  |> last()
  |> pivot(rowKey: ["station"], columnKey: ["_field"], valueColumn: "_value")
  |> map(fn: (r) => {
      t_norm = clamp01(x: (r.temperature - 20.0) / 30.0)
      h_norm = clamp01(x: (60.0 - r.humidity) / 50.0)
      v_norm = clamp01(x: r.wind / 60.0)
      risk = 100.0 * (0.40 * t_norm + 0.35 * h_norm + 0.25 * v_norm)
      return {
        station: r.station,
        _value: if risk < 0.0 then 0.0 else if risk > 100.0 then 100.0 else risk
      }
  })
