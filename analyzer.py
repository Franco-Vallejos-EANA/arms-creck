import pandas as pd
from modules.tools.Configuration.config_env import config
from modules.tools.DataFrame.DataFrame_csv import guardar_df_csv, cargar_csv_df
from modules.tools.Log.Log import Log
from modules.tools.Sql.postgres.DatabaBasePG import DataBasePG
from modules.tools.DataFrame.DataFrame_tools import is_empty
pd.set_option('display.max_columns', None)
pd.set_option('display.max_row', None)

def init():
    Log(dir=r'.\log', console=True)
    df = pd.read_excel("./analisis/mayo/ANALISIS_MAYO.xlsx", "record_mached")
    # Detectar los repetidos en la columna
    df_rep = df[
    df["spatia_fpl_object_id"].notna() & 
    df.duplicated("spatia_fpl_object_id", keep=False)
]
    print(df_rep)

    df_clean = df_rep[
        df_rep["flight_type"].str.strip().isin(["G", "S", "N", "X"]) &
        (df_rep["callsign"].str.strip().str[:2] != "LQ") &
        (
            (
                (~df["dep_aero"].str.strip().str[:2].isin(["SA", "ZZ"])) |
                (~df["arr_aero"].str.strip().str[:2].isin(["SA", "ZZ"]))
            ) 
            &
            (
               (
                ~df_rep["dep_aero"].str.strip().str.startswith("A") &
                ~df_rep["arr_aero"].str.strip().str.startswith("A")
                )
            )
        )
        ]
    guardar_df_csv(df_clean, "df_rep_clean.csv", "./" )
if __name__ == "__main__":
    init()
