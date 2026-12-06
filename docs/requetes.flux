import "math"

a = 17.62
b = 243.12

from(bucket: "iot")
  |> range(start: -10m)
  |> filter(fn: (r) => r._measurement == "climate")
  |> filter(fn: (r) => r._field == "temperature" or r._field == "humidity")
  |> pivot(rowKey: ["_time", "node"], columnKey: ["_field"], valueColumn: "_value")
  |> map(fn: (r) => {
      rh = if r.humidity < 1.0 then 1.0 else if r.humidity > 100.0 then 100.0 else r.humidity
      g = math.log(x: rh / 100.0) + a * r.temperature / (b + r.temperature)
      return {_time: r._time, node: r.node, _value: b * g / (a - g), _field: "dew_point"}
  })
