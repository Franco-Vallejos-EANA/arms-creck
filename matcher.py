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
    "SB": 10,
    "SC": 8,
    "SL": 8,
    "SP": 10,
    "SA": 6,
    "ZZ": 6,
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

def search_callsign_arms(tt, arms_frame):
    """Busca coincidencias en arms por callsign o matrícula."""
    if pd.isna(tt["reg"]) or tt["reg"] == "":
        # si no hay matrícula, comparo por callsign
        cond_flight = arms_frame["flight_id"] == tt["callsign"]
    else:
        # si hay matrícula, comparo por matrícula
        cond_flight = arms_frame["item18_reg_num"] == tt["reg"]
    return arms_frame[cond_flight].copy()


def search_estime_departure_arms(tt, arms_frame, stresshold=None, status=True):
    """Busca coincidencias en arms por callsign, matrícula y ventana horaria alrededor del mínimo del record."""
    if pd.isna(tt["reg"]) or tt["reg"] == "":
        # si no hay matrícula, comparo por callsign
        cond_flight = arms_frame["flight_id"] == tt["callsign"]
    else:
        # si hay matrícula, comparo por matrícula
        cond_flight = arms_frame["item18_reg_num"] == tt["reg"]
    if stresshold:
        cond_date = (
            (arms_frame["datetime_dep"] <= (pd.to_datetime(tt["minimo"]) + stresshold)) &
            (arms_frame["datetime_dep"] >= (pd.to_datetime(tt["minimo"]) - stresshold))
        )
    else:
        cond_date = True

    cond_dep = (
        (tt["dep_aero"] == arms_frame["dep_ad"]) |
        (tt["dep_aero"] == 'ZZZZ')
    )
    if status:
        cond_status = (
            ~arms_frame["status"].isin(["DELETED", "INCOMPLETE", "CANCELLED"])
        )
    else:
        cond_status = (
            arms_frame["status"].isin(["DELETED", "INCOMPLETE", "CANCELLED"])
        )

    return arms_frame[cond_flight & cond_date & cond_dep & cond_status].copy()


def match_record(df_record, df_arms):
    """Itera sobre record y busca coincidencias en arms."""
    errores = 0
    Log().init_progressbar(len(df_record))
    df_record["match"] = False
    df_record["spatia_fpl_object_id"] = pd.NA
    for i, tt in df_record.iterrows():
        stresshold = _get_stresshold(tt['arr_aero'], tt["dep_aero"])
        filtered_df = search_estime_departure_arms(tt, df_arms, stresshold)
        # Caso 1: encontró coincidencia dentro de la ventana    
        if len(filtered_df) > 0:
            closest_idx = (filtered_df["datetime_dep"] - tt['minimo']).abs().idxmin()
            spatia_id = filtered_df.loc[closest_idx, "spatia_fpl_object_id"]
            first_wp = filtered_df.loc[closest_idx, "datetime_dep"]

            df_record.at[i, "First Nearest Waypoint"] = first_wp
            df_record.at[i, "spatia_fpl_object_id"] = spatia_id
            df_record.at[i, "match"] = True
            continue

        # Caso 2: encontró coincidencia dentro de la ventana de los no facturados
        filtered_df = search_estime_departure_arms(tt, df_arms, stresshold, False)

        if len(filtered_df) > 0:
            closest_idx = (filtered_df["datetime_dep"] - tt['minimo']).abs().idxmin()
            spatia_id = filtered_df.loc[closest_idx, "spatia_fpl_object_id"]
            first_wp = filtered_df.loc[closest_idx, "datetime_dep"]
            status = filtered_df.loc[closest_idx, "status"]

            df_record.at[i, "First Nearest Waypoint"] = first_wp
            df_record.at[i, "spatia_fpl_object_id"] = spatia_id
            df_record.at[i, "status"] = status
            continue

        # Caso 2: busca coincidencia sin stresshold
        filtered_df = search_estime_departure_arms(tt, df_arms)
        if len(filtered_df) > 0:
            try:
                closest_idx = (filtered_df["datetime_dep"] - tt['minimo']).abs().idxmin()
                first_wp = filtered_df.loc[closest_idx, "datetime_dep"]
                df_record.at[i, "First Nearest Waypoint"] = first_wp
                df_record.at[i, "status"] = "match_without_stresshold"
                continue
            except Exception as e:
                Log().add_entry(f"""{e}
                {filtered_df}
                {tt}
                """)

        filtered_df = search_callsign_arms(tt, df_arms)
        if not filtered_df.empty:
            try:
                closest_idx = (filtered_df["datetime_dep"] - tt['minimo']).abs().idxmin()
                first_wp = filtered_df.loc[closest_idx, "datetime_dep"]
                dep_real = filtered_df.loc[closest_idx, "dep_ad"]
                dest_real = filtered_df.loc[closest_idx, "dest_ad"]

                df_record.at[i, "First Nearest Waypoint"] = first_wp
                df_record.at[i, "Real Departure"] = dep_real
                df_record.at[i, "Real Arrival"] = dest_real
                df_record.at[i, "status"] = "match_other_dep"
                continue
            except Exception as e:
                Log().add_entry(f"""{e}
                {filtered_df}
                {tt}
                """)

        # Caso 4: no encontró nada
        errores += 1
        if pd.isna(tt["reg"]) or tt["reg"] == "":
            # si no hay matrícula, comparo por callsign
            cond_flight = df_arms["flight_id"] == tt["callsign"]
        else:
            # si hay matrícula, comparo por matrícula
            cond_flight = df_arms["item18_reg_num"] == tt["reg"]
        cond_flight_arms = (
            (df_arms["dep_ad"] == tt["dep_aero"])
        )
        Log().add_entry(
            f"""
            --------------------Record couldnt cross---------------------------
        callsign: {tt["callsign"]}
        reg: {tt["reg"]}
        Origen: {tt["dep_aero"]}
        Destino: {tt["arr_aero"]}
        departure_time: {tt["minimo"]}
        Arms que se asemejan:
        
        {df_arms[cond_flight & cond_flight_arms]}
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
    return df_record



# =============================================================================
# FUNCIÓN PRINCIPAL
# =============================================================================

def init():
    Log(dir=r'.\log', console=True)
    """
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
    
    # --- Preprocesamiento record ---
    df_arms = df_arms.reset_index(drop=True)
    df_arms_noinvoiced = df_arms.reset_index(drop=True)
    df_record = df_record.reset_index(drop=True)
    df_record["minimo"] = pd.to_datetime(df_record["minimo"], errors="coerce", utc=True)

    df_record["fuid"] = df_record["fuid"].astype(str).str.strip()

    df_record["fuid"] = df_record["fuid"].apply(normalize_str)

    df_record["callsign"] = df_record["callsign"].astype(str).str.strip()
    df_record["fuid"] = df_record["fuid"].apply(
        lambda x: str(int(x)) if isinstance(x, (int, float)) and float(x).is_integer() else str(x)
    )

    # --- Cruzar FUID entre arms y record ---
    cond = df_arms["spatia_fpl_object_id"].isin(["fuid"])
    df_arms["FUID_EQ"] = df_arms["spatia_fpl_object_id"].where(cond)

    # --- Match detallado ---
    df_record = match_record(df_record, df_arms)
    """
    df_arms = cargar_csv_df("post_process_arms.csv", "./")
    df_record = cargar_csv_df("post_process_record.csv", "./")
    print(df_record)
    # --- Normalizar datetimes ---
    df_arms = set_datetime_no_localize(df_arms)
    df_record = set_datetime_no_localize(df_record)

    # --- Guardar resultados ---
    #guardar_df_csv(df_record, "post_process_record.csv", ".\\")
    #guardar_df_csv(df_arms, "post_process_arms.csv", ".\\")

    df_arms  = df_arms.sort_values(by=["item18_reg_num", "datetime_dep"])
    df_record = df_record.sort_values(by=["reg", "minimo"])

    with pd.ExcelWriter("df_arms_record.xlsx", mode="w") as f:
        # 6) Records en rango que no aparecen en arms
        df_record["minimo"] = pd.to_datetime(df_record["minimo"])
        df = df_record[(df_record["minimo"] >= "2025-06-01") & (df_record["minimo"] < "2025-07-01")]
        df = set_datetime_no_localize(df)
        df[df["match"]].to_excel(f, index=False, sheet_name="record_mached")
        print(df)
        df[
        (~df["match"]) &
        df["flight_type"].str.strip().isin(["G", "S", "N", "X"]) &
        (df["callsign"].str.strip().str[:2] != "LQ") &
        (
            (
                (~df["dep_aero"].str.strip().str[:2].isin(["SA", "ZZ"])) |
                (~df["arr_aero"].str.strip().str[:2].isin(["SA", "ZZ"]))
            )
            &
            (
                ~df["dep_aero"].str.strip().str.startswith("A") |
                ~df["arr_aero"].str.strip().str.startswith("A")
            )
        )
        ].to_excel(f, index=False, sheet_name="record_nm_noTU_int")
        df[
        (~df["match"]) &
        df["flight_type"].str.strip().isin(["G", "S", "N", "X"]) &
        (df["callsign"].str.strip().str[:2] != "LQ") &
        (
            df["dep_aero"].str.strip().str[:2].isin(["SA", "ZZ"]) &
            df["arr_aero"].str.strip().str[:2].isin(["SA", "ZZ"]) &
            (
                ~df["dep_aero"].str.strip().str.startswith("A") |
                ~df["arr_aero"].str.strip().str.startswith("A")
            )
        )
        ].to_excel(f, index=False, sheet_name="record_nm_noTU_noint")
        df[(~df["match"]) & \
           ~df["flight_type"].str.strip().isin(["G", "S", "N", "X"])
           ].to_excel(f, index=False, sheet_name="record_nm_TU")

if __name__ == "__main__":
    init()

#586 128