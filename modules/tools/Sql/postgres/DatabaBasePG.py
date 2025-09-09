from ...Configuration.config_env import config
from ..Exception.DuplicateException import DuplicateException
from ..Exception.ReferenceException import ReferenceException
import psycopg2
from psycopg2 import sql, Error as PgError
from psycopg2.extras import DictCursor

class DataBasePG:
    __instance = None
    
    def __new__(cls):
        if cls.__instance is None:
            cls.__instance = super(DataBasePG, cls).__new__(cls)
            cls.__instance.__initialized = False
        return cls.__instance
    
    def __init__(self):
        if not self.__initialized:
            try:
                self.conn = None
                self.get_DB_connection()
                self.__initialized = True
            except Exception as e:
                raise Exception(f"Error initializing database connection: {e}")

    def get_DB_connection(self):
        """Establece la conexión a la base de datos si no existe"""
        if self.conn is None:
            try:
                self.conn = psycopg2.connect(
                    host=config["SERVER_PG"],
                    port=config["PORT_PG"],
                    database=config["DATABASE_PG"],
                    user=config["DATABASE_USER_PG"],
                    password=config["DATABASE_PASSWORD_PG"],
                    cursor_factory=DictCursor
                )
                self.conn.autocommit = False
            except PgError as e:
                raise Exception(f"Database connection failed: {e}")
            except KeyError as e:
                raise Exception(f"Missing configuration: {e}")
        return self.conn
    
    def execute_sp(self, sp_name, params=None):
        conn = self.get_DB_connection()
        cursor = conn.cursor()
        
        processed_params = {}
        for key, value in params.items():
            if value is None:
                processed_params[key] = None
            elif key in ['message_id', 'message_group']:
                processed_params[key] = str(value).ljust(14)[:14]
            else:
                processed_params[key] = value
        
        try:
            placeholders = ', '.join(['%s'] * len(processed_params))
            param_names = ', '.join(processed_params.keys())
            
            query = sql.SQL("CALL {}({})").format(
                sql.Identifier(sp_name),
                sql.SQL(param_names)
            )
            
            cursor.execute(query, tuple(processed_params.values()))
            conn.commit()
            return cursor
        except PgError as e:
            conn.rollback()
            error_message = str(e)
            if "duplicate key" in error_message.lower():
                raise DuplicateException(f"Duplicate key violation: {error_message}")
            elif "foreign key" in error_message.lower():
                raise ReferenceException(f"Reference error: {error_message}")
            else:
                raise e
        finally:
            cursor.close()

    def execute_query(self, query: str, params: tuple = None, fetch: bool = True):
        """
        Ejecuta una consulta SQL y retorna los resultados si corresponde
        
        Args:
            query (str): Consulta SQL a ejecutar
            params (tuple, optional): Parámetros para la consulta. Defaults to None.
            fetch (bool, optional): Si es True retorna resultados (para SELECT). 
                                Si es False (para INSERT/UPDATE/DELETE) retorna None. Defaults to True.
        
        Returns:
            list/None: Resultados de la consulta o None
        
        Raises:
            Exception: Si hay error en la consulta
        """
        conn = None
        cursor = None
        try:
            conn = self.get_DB_connection()
            cursor = conn.cursor()
            
            # Ejecutar la consulta
            cursor.execute(query, params)
            
            if not fetch:
                conn.commit()
                return None
            
            # Obtener resultados si es una consulta SELECT
            result = cursor.fetchall()
            conn.commit()
            return result
            
        except PgError as e:
            if conn:
                try:
                    conn.rollback()
                except Exception:
                    pass
            raise Exception(f"Query execution failed: {e}\nQuery: {query}\nParams: {params}")
        finally:
            if cursor:
                cursor.close()
        
    def close_connection(self):
        """Cierra la conexión si está abierta"""
        if self.conn is not None:
            try:
                self.conn.close()
                self.conn = None
                self.__initialized = False
                DataBasePG.__instance = None
            except Exception as e:
                raise Exception(f"Error closing database connection: {e}")

    def __del__(self):
        """Destructor que asegura que la conexión se cierre"""
        self.close_connection()


def get_drivers_versions():
    return "psycopg2 doesn't use ODBC drivers"