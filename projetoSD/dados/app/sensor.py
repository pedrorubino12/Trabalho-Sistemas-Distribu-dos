import os
from datetime import timezone

from influxdb_client import InfluxDBClient


def buscar_leituras(inicio, fim):
    inicio = inicio.astimezone(timezone.utc).isoformat()
    fim = fim.astimezone(timezone.utc).isoformat()
    consulta = f'''
    from(bucket: "{os.environ["INFLUX_BUCKET"]}")
      |> range(start: {inicio}, stop: {fim})
      |> filter(fn: (r) => r._measurement == "measurements")
      |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
    '''
    with InfluxDBClient(url=os.environ["INFLUX_URL"],
                        token=os.environ["INFLUX_TOKEN"],
                        org=os.environ["INFLUX_ORG"]) as cliente:
        tabelas = cliente.query_api().query(consulta)

    leituras = [
        {
            "horario": r.get_time(),
            "temperatura": r.values.get("temperature"),
            "umidade": r.values.get("humidity"),
            "pressao": r.values.get("pressure"),
            "rssi": r.values.get("rssi"),
        }
        for tabela in tabelas
        for r in tabela.records
    ]
    return sorted(leituras, key=lambda x: x["horario"])