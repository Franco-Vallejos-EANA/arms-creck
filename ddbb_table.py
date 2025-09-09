
import pandas as pd
from modules.tools.Configuration.config_env import config
from modules.tools.DataFrame.DataFrame_csv import guardar_df_csv, cargar_csv_df
from modules.tools.Log.Log import Log
from modules.tools.Sql.postgres.DatabaBasePG import DataBasePG
from modules.tools.DataFrame.DataFrame_tools import is_empty
from modules.tools.Sql.sqlserver.DatabaBaseSV import DataBaseSV

def get_bbdd_table_cronos(min_date, max_date):
    result = DataBaseSV().execute_query(f"""
        WITH cte AS (
            SELECT index_rec, index_cronos, fuid, minimo, maximo, callsign, reg, dep_aero, arr_aero, flight_type, acft_type, distance, ett,
                ROW_NUMBER() OVER (PARTITION BY fuid ORDER BY minimo ASC) AS rn
            FROM [RECORD_NEW].[RECORD_MINMAX_ALL]
            WHERE fuid IS NOT NULL
            )
        SELECT index_rec, index_cronos, fuid, minimo, maximo, callsign, reg, dep_aero, arr_aero, flight_type, acft_type, distance, ett
        FROM cte
        WHERE rn = 1
            AND minimo >= DATEADD(DAY, 1, CAST('{min_date}' AS DATE))
            AND minimo <= CAST('{max_date}' AS DATE)
            AND DATEADD(MINUTE, 5, minimo) <= maximo
        ORDER BY minimo;
    """)
    columns = ["index_rec", "index_cronos", "fuid", "minimo", "maximo", "callsign", "reg", "dep_aero", "arr_aero", "flight_type", "acft_type", "distance", "ett"]
    df = pd.DataFrame(data=result, columns=columns)
    
    df["minimo"] = pd.to_datetime(df["minimo"], errors="coerce", utc=True)
    return df

def init():
    Log(console=True)
    
    df_arms = cargar_csv_df("arms_completo_actualizado.csv", "./")
    df_arms["datetime_dep"] = pd.to_datetime(df_arms["datetime_dep"], errors="coerce", utc=True)
    
    min_date = df_arms["datetime_dep"].min()
    max_date = df_arms["datetime_dep"].max()

    print(min_date)
    print(max_date)

    df_ddbb = get_bbdd_table_cronos(min_date, max_date)
    df_ddbb["callsign"] = df_ddbb["callsign"].apply(
    lambda x : x.strip() if not is_empty(x) else x
)
    df_ddbb["reg"] = df_ddbb["reg"].apply(
    lambda x : x.strip() if not is_empty(x) else x
)
    df_ddbb["minimo"] = df_ddbb["minimo"].astype(str).str.zfill(4)
    df_ddbb = df_ddbb.astype({"index_cronos":"Int64"})
    df_ddbb["fuid"] = df_ddbb["fuid"].apply(
        lambda x: str(int(x)) if isinstance(x, (int, float)) and float(x).is_integer() else str(x)
    )

    guardar_df_csv(df_ddbb, 'record.csv', "./")

    
if __name__ == "__main__":
    init()





