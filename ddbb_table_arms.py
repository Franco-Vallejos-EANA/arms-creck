
import pandas as pd
from modules.tools.Configuration.config_env import config
from modules.tools.DataFrame.DataFrame_csv import guardar_df_csv, cargar_csv_df
from modules.tools.Log.Log import Log
from modules.tools.Sql.postgres.DatabaBasePG import DataBasePG
from modules.tools.DataFrame.DataFrame_tools import is_empty
from modules.tools.Sql.sqlserver.DatabaBaseSV import DataBaseSV


def get_bbdd_table_cronos(min_date, max_date):
    result = DataBasePG().execute_query(f"""
    with mtow_table AS(
	select registration_number, mtow_override,
	ROW_NUMBER() over (partition by registration_number order by registration_number) as rn
	from abms.aircraft_registrations
    ),
    mtow_table_unique as (
        select registration_number, mtow_override, rn
        from mtow_table
        where rn = 1
    )
    SELECT 
    fm.id, status, movement_type, spatia_fpl_object_id, date_of_flight, dep_time, flight_id, flight_type, aircraft_type, dep_ad, dest_ad, arrival_ad, item18_reg_num, actual_departure_time, fm.exempt_enroute_charges, led.invoice_number, invoice_amount, fm.actual_mtow, ar.mtow_override,
        (date_trunc('day', date_of_flight AT TIME ZONE '-03')::date  + 
        make_time(
            substring(dep_time from 1 for 2)::int,  -- horas
            substring(dep_time from 3 for 2)::int,  -- minutos
            0                                       -- segundos
        )
        )::timestamp AS datetime_dep
    from abms.flight_movements fm
    left join abms.billing_ledgers as led
    on fm.enroute_invoice_id = led.id
    left join mtow_table_unique as ar
    on ar.registration_number = fm.item18_reg_num
    where date_of_flight >= '2025-05-31'
    and date_of_flight < '2025-06-30'
    order by fm.date_of_flight, fm.dep_time
    """)
    columns = ["id","status","movement_type","spatia_fpl_object_id","date_of_flight","dep_time","flight_id","flight_type","aircraft_type","dep_ad","dest_ad","arrival_ad","item18_reg_num","actual_departure_time","fm.exempt_enroute_charges","led.invoice_number","invoice_amount","fm.actual_mtow","ar.mtow_override","datetime_dep"]
    df = pd.DataFrame(data=result, columns=columns)
    
    df["datetime_dep"] = pd.to_datetime(df["datetime_dep"], errors="coerce", utc=True)
    return df

def init():
    Log(console=True)
    
    df_ddbb = get_bbdd_table_cronos(0,0)
    df_ddbb["dep_time"] = df_ddbb["dep_time"].astype(str).str.zfill(4)
    df_ddbb["date_of_flight"] = pd.to_datetime(df_ddbb["date_of_flight"], errors="coerce", utc=True)

    
    df_ddbb["flight_id"] = df_ddbb["flight_id"].apply(
    lambda x : x.strip() if not is_empty(x) else x
)
    df_ddbb["item18_reg_num"] = df_ddbb["item18_reg_num"].apply(
    lambda x : x.strip() if not is_empty(x) else x
)
    guardar_df_csv(df_ddbb, 'arms_completo_actualizado.csv', "./")

    
if __name__ == "__main__":
    init()





