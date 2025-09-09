import pandas as pd
from modules.tools.Configuration.config_env import config
from modules.tools.DataFrame.DataFrame_csv import guardar_df_csv, cargar_csv_df
from modules.tools.Log.Log import Log
from modules.tools.Sql.postgres.DatabaBasePG import DataBasePG
from modules.tools.DataFrame.DataFrame_tools import is_empty

def get_bbdd_table_cronos():
    result = DataBasePG().execute_query(f"""
        WITH cte AS (
            SELECT index_rec, index_cronos, fuid, minimo, callsign, reg, dep_aero, arr_aero, fir,
                ROW_NUMBER() OVER (PARTITION BY fuid ORDER BY minimo ASC) AS rn
            FROM [RECORD].[RECORD_MINMAX_ALL]
            WHERE fuid IS NOT NULL
            )
        SELECT index_rec, index_cronos, fuid, minimo, callsign, reg, dep_aero, arr_aero, fir
        FROM cte
        WHERE rn = 1
            AND minimo >= DATEADD(DAY, -1, CAST('{min_date}' AS DATE))
            AND minimo <= DATEADD(DAY,  1, CAST('{max_date}' AS DATE))
    """)
    columns = ["spatia_fpl_object_id", "date_of_flight", "dep_time", "flight_id", "item18_reg_num", "dep_ad", "dest_ad"]
    df = pd.DataFrame(data=result, columns=columns)
    
    df["date_of_flight"] = pd.to_datetime(df["date_of_flight"], errors="coerce", utc=True)
    return df

def check_cronos(df, early_dep_stresshold, late_dep_stresshold):
    errores=0
    df["error"] = False
    df["error_list"] = " "
    Log().init_progressbar(len(df))
    for i in range(0, len(df)-1):
        separator = ""
        tt = df.iloc[i]
        planned_departure_timestamp = tt["planned_departure_timestamp"]
        if not (planned_departure_timestamp - early_dep_stresshold) <= tt["datetime"] <= (planned_departure_timestamp + late_dep_stresshold):
            df.loc[i, "error"] = True
            planned_departure_timestamp = planned_departure_timestamp + pd.Timedelta(days=1)
            if (planned_departure_timestamp - early_dep_stresshold) <= tt["datetime"] <= (planned_departure_timestamp + late_dep_stresshold):
                df.loc[i, "error_list"] = "Departure time wrong formated"
            else:
                df.loc[i, "error_list"] = "Departure time out of range"
            separator = " | "
        if not tt["flight_id_x"] == tt["flight_id_y"]:
            df.loc[i, "error"] = True
            df.loc[i, "error_list"] = df.loc[i, "error_list"] + separator + "Flight ID mismatch"
            separator = " | "
        if not is_empty(tt["reg_value"]) and not is_empty(tt["item18_reg_num"]) and not tt["item18_reg_num"].strip().replace(" ", "") in tt["reg"].strip().replace(" ", ""):
            df.loc[i, "error"] = True
            
            df.loc[i, "error_list"] = df.loc[i, "error_list"] + separator + "Reg number mismatch"
            separator = " | "
        if not tt["dep_ad"] == "ZZZZ" and not tt["departure_ad"] == "ZZZZ" and not tt["dep_ad"] == tt["departure_ad"]:
            df.loc[i, "error"] = True
            
            df.loc[i, "error_list"] = df.loc[i, "error_list"] + separator + "Departure AD mismatch"
            separator = " | "
            
        Log().update_progressbar(i)
    if errores:
        Log().add_entry(f"""
                        ---------------------Register couldnt cross---------------------------
                        "Errores count: {str(errores)}
                        -----------------------------------------------------------------------
                        """)
    Log().finish_progressbar()
    return df

def search_callsign_fpl(tt, fpl_frame):
    cond_flight = ((fpl_frame["callsign"] == tt["flight_id"]) | (fpl_frame["reg"] == tt["item18_reg_num"]))
    return fpl_frame[
        cond_flight
    ].copy() 

def seach_estime_departure(tt, fpl_frame, late_dep_stresshold, early_dep_stresshold):
    cond_flight = ((fpl_frame["callsign"] == tt["flight_id"]) | (fpl_frame["reg"] == tt["item18_reg_num"]))
    if late_dep_stresshold and early_dep_stresshold:
        cond_date = (fpl_frame["minimo"] <= (pd.to_datetime(tt["datetime"]) + early_dep_stresshold)) & (fpl_frame["minimo"] >= (pd.to_datetime(tt["datetime"]) - late_dep_stresshold))
    else:
        cond_date = True
    cond_dep = ((fpl_frame["dep_aer"] == tt["dep_ad"]) | (fpl_frame["dep_aer"] == 'ZZZZ'))

    return fpl_frame[
        cond_flight
        & cond_date
        & cond_dep
    ].copy() 

def match_fpl(df, df_record, early_dep_stresshold, late_dep_stresshold):
    errores=0
    Log().init_progressbar(len(df))
    for i in range(0, len(df)-1):
        tt = df.iloc[i]
        filtered_df = seach_estime_departure(tt, df_record, late_dep_stresshold, early_dep_stresshold)
        len_filtered = len(filtered_df)
        if len_filtered > 0: 
            #Log().add_entry("entro primero")
            closest_idx = (filtered_df["minimo"] - tt['datetime']).abs().idxmin()
            FUID_value = filtered_df.loc[closest_idx, "fuid"]
            first_wp = filtered_df.loc[closest_idx, "minimo"]
            
            df.at[i, "First Nearest Waypoint"] = first_wp
            df.at[i, "FUID"] = FUID_value
            continue

    #Si llega a este punto no encontro considencia
        filtered_df = seach_estime_departure(tt, df_record, None, None)
        if len(filtered_df) > 0: 
            #Log().add_entry("entro segundo")
            #print("-----------------")
            #print("no encontro coincidencia")
            #print("-----------------")
            #print(filtered_df)
            
            try:
                closest_idx = (filtered_df["minimo"] - tt['datetime']).abs().idxmin()
                first_wp = filtered_df.loc[closest_idx, "minimo"]
                #print(filtered_df.loc[closest_idx, "minimo"])
                df.at[i, "First Nearest Waypoint"] = first_wp
                continue
            except Exception as e:
                print(e)
                print(filtered_df)
                print(tt)
        else:
            filtered_df = search_callsign_fpl(tt, df_record)
            #Log().add_entry("entro tercero")
            if not filtered_df.empty:
                try:
                    closest_idx = (filtered_df["minimo"] - tt['datetime']).abs().idxmin()
                    first_wp = filtered_df.loc[closest_idx, "minimo"]
                    dep_real = filtered_df.loc[closest_idx, "dep_aer"]
                    #print(filtered_df.loc[closest_idx, "minimo"])
                    df.at[i, "First Nearest Waypoint"] = first_wp
                    df.at[i, "Real Departure"] = dep_real
                    continue
                except Exception as e:
                    print(e)
                    print(filtered_df)
                    print(tt)

        errores+=1
        cond_flight_fpl = ((df_record["callsign"] == tt["flight_id"]) | (df_record["reg"] == tt["item18_reg_num"])) & (df_record["dep_aer"] == tt["dep_ad"])
        Log().add_entry(
            f"""
            --------------------Register couldnt cross---------------------------
        callsign: {tt["flight_id"]}
        reg: {tt["item18_reg_num"]}
        Origen: {tt["dep_ad"]}
        Destino: {tt["dest_ad"]}
        departure_time: {tt["datetime"]}
        Planes de vuelo que se asemejan
        
        {df_record[cond_flight_fpl]}
        ----------------------------------------------------------------------            
"""
        )
        Log().update_progressbar(i)
    if errores:
        Log().add_entry(f"""
                        ---------------------Register couldnt cross---------------------------
                        "Errores count: {str(errores)}
                        -----------------------------------------------------------------------
                        """)
    Log().finish_progressbar()
    return df

def set_datetime_no_localize(df):    
    df = df.copy()
    for col in df.select_dtypes(include=["datetimetz"]).columns:
        df[col] = df[col].dt.tz_localize(None)
    return df


def init():
    Log(console=True)
    """
    df_ddbb = get_bbdd_table_cronos()
    df_ddbb["flight_id"] = df_ddbb["flight_id"].apply(
    lambda x : x.strip() if not is_empty(x) else x
)
    df_ddbb["item18_reg_num"] = df_ddbb["item18_reg_num"].apply(
    lambda x : x.strip() if not is_empty(x) else x
)
    df_ddbb["dep_time"] = df_ddbb["dep_time"].astype(str).str.zfill(4)

    df_ddbb["datetime"] = pd.to_datetime(
        df_ddbb["date_of_flight"].dt.strftime("%Y-%m-%d") + " " +
        df_ddbb["dep_time"].str[:2] + ":" + df_ddbb["dep_time"].str[2:],
        format="%Y-%m-%d %H:%M"
    )
    df_ddbb["spatia_fpl_object_id"] = df_ddbb["spatia_fpl_object_id"].astype("Int64")
    print(df_ddbb)
    guardar_df_csv(df_ddbb, 'arms.csv', "./")
"""

    df_cronos = cargar_csv_df("cronos.csv", "./")
    df_arms = cargar_csv_df("df_record.csv", "./")
    #df_record = cargar_csv_df("record.csv", "./")
    #df_arms = df_arms[~df_arms["status"].isin(["DELETED", "INCOMPLETE", "CANCELLED"])]
    df_arms["spatia_fpl_object_id"] = df_arms["spatia_fpl_object_id"].astype("Int64")
    #df_arms_nm = df_arms[df_arms["spatia_fpl_object_id"].isna()]
    df_arms = df_arms[~df_arms["spatia_fpl_object_id"].isna()]
    #guardar_df_csv(df_arms_nm, 'arms_nm.csv', "./")
    #df_arms["dep_time"] = df_arms["dep_time"].astype(str).str.zfill(4)
    #df_arms["date_of_flight"] = pd.to_datetime(df_arms["date_of_flight"], errors="coerce", utc=True)
    #df_arms["datetime"] = pd.to_datetime(
    #    df_arms["date_of_flight"].dt.strftime("%Y-%m-%d") + " " +
    #    df_arms["dep_time"].str[:2] + ":" + df_arms["dep_time"].str[2:],
    #    format="%Y-%m-%d %H:%M"
    #)
    #df_record["minimo"] = pd.to_datetime(df_record["minimo"], errors="coerce", utc=True)
    df_arms["datetime"] = pd.to_datetime(df_arms["datetime"], errors="coerce", utc=True)
    #df = match_fpl(df_arms, df_record, pd.Timedelta(hours=6), pd.Timedelta(hours=6))
    
    df = df_arms.merge(
        right=df_cronos,
        how="left",
        right_on="catalogue_fpl_object_id",
        left_on="spatia_fpl_object_id"
    )
    pd.set_option('display.max_columns', None)
    pd.set_option('display.max_row', None)
    df["reg"] = df["other_info"].str.extract(r"REG/([^/]+?)(?=\s+[A-Z]{2,}/|$)")
    df["planned_departure_timestamp"] = pd.to_datetime(df["planned_departure_timestamp"], errors="coerce", utc=True)
    df["catalogue_date"] = pd.to_datetime(df["catalogue_date"], errors="coerce", utc=True)

    df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce", utc=True)
    df = check_cronos(df, pd.Timedelta(hours=6), pd.Timedelta(hours=6))
    
    df_errors = df[df["error"]]
    df = set_datetime_no_localize(df)
    df_errors = set_datetime_no_localize(df_errors)
    # crear columna booleana si contiene el error

    #guardar_df_csv(df, 'df_record.csv', "./")
    with pd.ExcelWriter("cronos_errors.xlsx", mode="w") as f:
        df_errors.to_excel(f, index=False, sheet_name="cronos_errors")
        df[~df["error"]].to_excel(f, index=False, sheet_name="cronos_ok")

        # usar .loc para evitar warning
        df_errors.loc[:, "has_dep_time_error"] = df_errors["error_list"].fillna("").str.contains("Departure time wrong formated")    

        # agrupar sobre df_errors
        resultado = df_errors.groupby("dep_ad")["has_dep_time_error"].sum().reset_index(name="count_dep_time_error")
        print(resultado[resultado["count_dep_time_error"] > 0])

        # exportar solo los registros con ese error
        df_errors[df_errors["has_dep_time_error"]].to_excel(f, index=False, sheet_name="dep_time_errors")

        # usar .loc para evitar warning
        df_errors.loc[:, "has_dep_range_time_error"] = df_errors["error_list"].fillna("").str.contains("Departure time out of range")    

        # agrupar sobre df_errors
        resultado = df_errors.groupby("dep_ad")["has_dep_range_time_error"].sum().reset_index(name="count_dep_time_error")
        #print(resultado[resultado["count_dep_time_error"] > 0])

        # exportar solo los registros con ese error
        df_errors[df_errors["has_dep_range_time_error"]].to_excel(f, index=False, sheet_name="dep_range_time_errors")
        mask = df.groupby("spatia_fpl_object_id")[["planned_departure_timestamp", "item18_reg_num", "departure_ad"]].transform("nunique") > 1

        # filtrar los que cumplen esa condición
        duplicados = df[mask]
        ordenado = duplicados.sort_values(by=["spatia_fpl_object_id", "planned_departure_timestamp"])

        print(duplicados)
        ordenado.to_excel(f, index=False, sheet_name="duplicados")

        df[df["FUID"].isna()].to_excel(f, index=False, sheet_name="NOFUID")

    
if __name__ == "__main__":
    init()





