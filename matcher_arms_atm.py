import pandas as pd
import unicodedata
from datetime import time

from modules.tools.Configuration.config_env import config
from modules.tools.DataFrame.DataFrame_csv import guardar_df_csv, cargar_csv_df
from modules.tools.Log.Log import Log
from modules.tools.Sql.postgres.DatabaBasePG import DataBasePG
from modules.tools.DataFrame.DataFrame_tools import is_empty

pd.set_option('display.max_columns', None)
pd.set_option('display.max_row', None)


# =============================================================================
# CONFIGURACIONES Y CONSTANTES
# =============================================================================

STRESSHOLD_CODE = {
    "SB": 12,
    "SC": 10,
    "SL": 10,
    "SP": 12,
    "SA": 8,
    "ZZ": 8,
}

NATIONAL_CODE = ['SA', 'ZZ']


# =============================================================================
# FUNCIONES AUXILIARES
# =============================================================================

def normalize_str(x):
    """Normaliza strings eliminando espacios, ceros a la izquierda y unicodes raros."""
    if pd.isna(x):
        return ""
    x = str(x).strip()
    x = x.lstrip("0") or "0"
    x = unicodedata.normalize("NFKC", x)
    return x


def _get_stresshold(arr_aero, dep_aero):
    """Devuelve la ventana horaria máxima según aeropuertos origen/destino."""
    time_dep = STRESSHOLD_CODE.get(dep_aero[:2], 20)
    time_arr = STRESSHOLD_CODE.get(arr_aero[:2], 20)
    return pd.Timedelta(hours=int(time_dep)) if time_dep > time_arr else pd.Timedelta(hours=int(time_arr))


def set_datetime_no_localize(df):
    """Elimina la zona horaria de todas las columnas datetime."""
    df = df.copy()
    for col in df.select_dtypes(include=["datetimetz"]).columns:
        df[col] = df[col].dt.tz_localize(None)
    return df


# =============================================================================
# FUNCIONES DE MATCH ENTRE ARMS Y RECORD
# =============================================================================

def search_callsign_arms(tt, df_record):
    """Busca coincidencias en arms por callsign o matrícula."""
    if pd.isna(tt["reg"]) or tt["reg"] == "":
        # si no hay matrícula, comparo por callsign
        cond_flight = df_record["callsign"] == tt["callsign"]
    else:
        # si hay matrícula, comparo por matrícula
        cond_flight = df_record["reg"] == tt["reg"]
    return df_record[cond_flight].copy()


def search_estime_departure_arms(tt, df_record, stresshold=None, status=True):
    """Busca coincidencias en arms por callsign, matrícula y ventana horaria alrededor del mínimo del record."""
    if pd.isna(tt["reg"]) or tt["reg"] == "":
        # si no hay matrícula, comparo por callsign
        cond_flight = df_record["callsign"] == tt["callsign"]
    else:
        # si hay matrícula, comparo por matrícula
        cond_flight = df_record["reg"] == tt["reg"]
    if stresshold:
        cond_date = (
            (df_record["minimo"] <= (pd.to_datetime(tt["datetime_dep"]) + stresshold)) &
            (df_record["minimo"] >= (pd.to_datetime(tt["datetime_dep"]) - stresshold))
        )
    else:
        cond_date = True

    cond_dep = (
        (tt["dep_aero"] == df_record["dep_aero"]) |
        (tt["dep_aero"] == 'ZZZZ')
    )

    return df_record[cond_flight & cond_date & cond_dep].copy()


def match_record(df_record, df_arms):
    """Itera sobre record y busca coincidencias en arms."""
    errores = 0
    Log().init_progressbar(len(df_arms))
    df_arms["match"] = False
    for i, tt in df_arms.iterrows():
        if tt["match"] == True:
            continue
        if not tt["status"] in ["INVOICED", "OTHER"]:
            continue
        stresshold = _get_stresshold(tt['arr_aero'], tt["dep_aero"])
        #stresshold = pd.Timedelta(days=1)
        filtered_df = search_estime_departure_arms(tt, df_record, stresshold)
        # Caso 1: encontró coincidencia dentro de la ventana    
        if len(filtered_df) > 0:
            closest_idx = (filtered_df["minimo"] - tt['datetime_dep']).abs().idxmin()
            spatia_id = filtered_df.loc[closest_idx, "fuid"]
            first_wp = filtered_df.loc[closest_idx, "minimo"]

            df_arms.at[i, "First Nearest Waypoint"] = first_wp
            df_arms.at[i, "FUID_SET"] = spatia_id
            df_arms.at[i, "match"] = True
            continue

        # Caso 2: busca coincidencia sin stresshold
        filtered_df = search_estime_departure_arms(tt, df_record)
        if len(filtered_df) > 0:
            try:
                closest_idx = (filtered_df["minimo"] - tt['datetime_dep']).abs().idxmin()
                first_wp = filtered_df.loc[closest_idx, "minimo"]
                df_arms.at[i, "First Nearest Waypoint"] = first_wp
                df_arms.at[i, "OBSERVATION"] = 'DATE ERROR'
                continue
            except Exception as e:
                Log().add_entry(f"""{e}
                {filtered_df}
                {tt}
                """)

        filtered_df = search_callsign_arms(tt, df_record)
        if not filtered_df.empty:
            try:
                closest_idx = (filtered_df["minimo"] - tt['datetime_dep']).abs().idxmin()
                first_wp = filtered_df.loc[closest_idx, "minimo"]
                dep_real = filtered_df.loc[closest_idx, "dep_aero"]
                dest_real = filtered_df.loc[closest_idx, "arr_aero"]

                df_arms.at[i, "First Nearest Waypoint"] = first_wp
                df_arms.at[i, "Real Departure"] = dep_real
                df_arms.at[i, "Real Arrival"] = dest_real
                df_arms.at[i, "OBSERVATION"] = "DEP/ARR ERROR"
                continue
            except Exception as e:
                Log().add_entry(f"""{e}
                {filtered_df}
                {tt}
                """)
        
        df_arms.at[i, "OBSERVATION"] = "ERROR REG"
        # Caso 4: no encontró nada
        errores += 1
        if pd.isna(tt["reg"]) or tt["reg"] == "":
            # si no hay matrícula, comparo por callsign
            cond_flight = df_record["callsign"] == tt["callsign"]
        else:
            # si hay matrícula, comparo por matrícula
            cond_flight = df_record["reg"] == tt["reg"]
        cond_flight_arms = (
            (df_record["dep_aero"] == tt["dep_aero"])
        )
        Log().add_entry(
            f"""
            --------------------Record couldnt cross---------------------------
        callsign: {tt["callsign"]}
        reg: {tt["reg"]}
        Origen: {tt["dep_aero"]}
        Destino: {tt["arr_aero"]}
        departure_time: {tt["datetime_dep"]}
        Arms que se asemejan:
        
        {df_record[cond_flight & cond_flight_arms]}
        ----------------------------------------------------------------------            
"""
        )
        Log().update_progressbar(i)

    if errores:
        Log().add_entry(f"""
                        ---------------------Record couldnt cross---------------------------
                        "Errores count: {str(errores)}
                        -----------------------------------------------------------------------
                        """)
    Log().finish_progressbar()
    return df_arms



# =============================================================================
# FUNCIÓN PRINCIPAL
# =============================================================================

def init():
    Log(dir=r'.\log', console=True)
    # --- Cargar datasets ---
    df_arms = cargar_csv_df("arms_completo_actualizado.csv", "./")
    df_record = cargar_csv_df("record.csv", "./")

    # --- Preprocesamiento arms ---
    df_arms["dep_time"] = df_arms["dep_time"].astype(str).str.zfill(4)
    df_arms["date_of_flight"] = pd.to_datetime(df_arms["date_of_flight"], errors="coerce", utc=True)
    df_arms["datetime_dep"] = pd.to_datetime(df_arms["datetime_dep"], errors="coerce", utc=True)
    df_arms["spatia_fpl_object_id"] = df_arms["spatia_fpl_object_id"].astype(str).str.strip()
    df_arms["spatia_fpl_object_id"] = df_arms["spatia_fpl_object_id"].apply(normalize_str)
    df_arms["spatia_fpl_object_id"] = (
    pd.to_numeric(df_arms["spatia_fpl_object_id"], errors="coerce")
      .astype("Int64")
)
    df_arms = df_arms[
    df_arms["status"].isin(["INVOICED", "OTHER"]) &
    df_arms["flight_type"].isin(["G", "N", "S"]) &
    (df_arms["callsign"].str.strip().str[:2] != "LQ") &
    ~df_arms["dep_aero"].str.strip().str.startswith("A") &
    ~df_arms["arr_aero"].str.strip().str.startswith("A") &
    (df_arms["invoice_amount"].fillna(0) > 0)
    ].copy()
    
    # --- Preprocesamiento record ---
    df_arms = df_arms.reset_index(drop=True)
    df_record = df_record.reset_index(drop=True)
    df_record["minimo"] = pd.to_datetime(df_record["minimo"], errors="coerce", utc=True)

    df_record["fuid"] = df_record["fuid"].astype(str).str.strip()

    df_record["fuid"] = df_record["fuid"].apply(normalize_str)

    df_record["callsign"] = df_record["callsign"].astype(str).str.strip()
    df_record["fuid"] = df_record["fuid"].apply(
        lambda x: str(int(x)) if isinstance(x, (int, float)) and float(x).is_integer() else str(x)
    )

    # Cruzar con df_record
    cond = df_arms["spatia_fpl_object_id"].isin(df_record["fuid"])

    # Crear columna FUID_EQ solo donde matchea
    df_arms["FUID_EQ"] = df_arms["spatia_fpl_object_id"].where(cond)

    # Crear columna match (True/False)
    df_arms["match"] = cond

    df_record["reg"] = df_record["reg"].replace("", pd.NA)  # tratar "" como nulo
    df_record["reg"] = df_record["reg"].fillna(df_record["callsign"])
    
    # --- Match detallado ---
    df_arms = match_record(df_record, df_arms)

    # --- Normalizar datetimes ---
    df_arms = set_datetime_no_localize(df_arms)
    df_record = set_datetime_no_localize(df_record)

    # --- Guardar resultados ---
    #guardar_df_csv(df_record, "post_process_record.csv", ".\\")
    #guardar_df_csv(df_arms, "post_process_arms.csv", ".\\")

    df_arms  = df_arms.sort_values(by=["reg", "datetime_dep"])
    df_record = df_record.sort_values(by=["reg", "minimo"])

    with pd.ExcelWriter("df_arms_record.xlsx", mode="w") as f:
        df_arms[df_arms["match"]].to_excel(f, index=False, sheet_name="match")
        df_arms[~df_arms["match"] &        
            df_arms["dep_aero"].str.strip().str[:2].isin(["SA", "ZZ"]) &
            df_arms["arr_aero"].str.strip().str[:2].isin(["SA", "ZZ"]) 
        ].to_excel(f, index=False, sheet_name="no_match_NOINT")
        df_arms[~df_arms["match"] & 
            (           
                ~df_arms["dep_aero"].str.strip().str[:2].isin(["SA", "ZZ"]) |
                ~df_arms["arr_aero"].str.strip().str[:2].isin(["SA", "ZZ"])
            ) 
        ].to_excel(f, index=False, sheet_name="no_match_INT")

if __name__ == "__main__":
    init()

#586 128