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
    df = pd.read_excel("./df_arms_record.xlsx", "record_mached")
    print(df)
    
if __name__ == "__main__":
    init()
