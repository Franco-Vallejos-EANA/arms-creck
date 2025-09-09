import os
from dotenv import load_dotenv

ATM_DIR_PATH = r'/atm'
LOG_DIR_PATH = r'/log'

load_dotenv()
config = {
    "SERVER_PG": os.getenv("SERVER_PG", ""),
    "PORT_PG": os.getenv("PORT_PG", ""),
    "DRIVER_PG": os.getenv("DRIVER_PG", ""),
    "DATABASE_PG": os.getenv("DATABASE_DNS_PG", ""),
    "DATABASE_USER_PG": os.getenv("DATABASE_USER_PG", ""),
    "DATABASE_PASSWORD_PG": os.getenv("DATABASE_PASSWORD_PG", ""),
    "SERVER_SV": os.getenv("SERVER_SV", ""),
    "PORT_SV": os.getenv("PORT_SV", ""),
    "DRIVER_SV": os.getenv("DRIVER_SV", ""),
    "DATABASE_SV": os.getenv("DATABASE_DNS_SV", ""),
    "DATABASE_USER_SV": os.getenv("DATABASE_USER_SV", ""),
    "DATABASE_PASSWORD_SV": os.getenv("DATABASE_PASSWORD_SV", ""),
    "ATM_DIR": os.getenv("ATM_DIR", ""),
    "LOG_DIR": os.getenv("LOG_DIR", LOG_DIR_PATH),
    "CONSOLE": os.getenv("CONSOLE", False),
    "DF_DIR": os.getenv("DF_DIR", "./results")
    }


