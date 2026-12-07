option task = {name: "downsample_climate_hourly", every: 1h}

from(bucket: "iot")
  |> range(start: -task.every)
  |> filter(fn: (r) => r._measurement == "climate")
  |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
  |> drop(columns: ["topic"])
  |> to(bucket: "iot_hourly", org: "univ-bejaia")
