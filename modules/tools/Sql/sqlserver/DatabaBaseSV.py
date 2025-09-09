from ...Configuration.config_env import config
from ..Exception.DuplicateException import DuplicateException
from ..Exception.ReferenceException import ReferenceException
import pytds

class DataBaseSV:
    __instance = None

    def __new__(cls):
        if cls.__instance is None:
            cls.__instance = super(DataBaseSV, cls).__new__(cls)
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
                self.conn = pytds.connect(
                    server=config["SERVER_SV"],
                    database=config["DATABASE_SV"],
                    user=config["DATABASE_USER_SV"],
                    password=config["DATABASE_PASSWORD_SV"],
                    use_tz=False
                )
            except pytds.OperationalError as e:
                raise Exception(f"Database connection failed: {e}")
            except KeyError as e:
                raise Exception(f"Missing configuration: {e}")
        return self.conn

    def execute_sp(self, sp_name, params=None, params_name=None):
        """
        Ejecuta un procedimiento almacenado con soporte para múltiples o único parámetro.

        Args:
            sp_name (str): Nombre del procedimiento almacenado.
            params (dict|any): Diccionario de parámetros o único valor.
            params_name (str): Nombre del parámetro si `params` es un único valor.

        Returns:
            list: Lista con los resultados combinados de todos los conjuntos devueltos.
        """
        try:
            conn = self.get_DB_connection()
            cursor = conn.cursor()

            # Preparar parámetros
            if isinstance(params, dict):
                sp_params = params
            elif params is not None and params_name is not None:
                sp_params = {params_name: params}
            else:
                sp_params = {}

            # Ejecutar procedimiento
            cursor.callproc(sp_name, sp_params)

            # Obtener resultados
            results = []
            while True:
                try:
                    rows = cursor.fetchall()
                    results.extend(rows)
                except Exception:
                    pass  # Puede ser que el set actual no tenga filas
                if not cursor.nextset():
                    break

            conn.commit()
            return results

        except Exception as e:
            conn.rollback()
            error_message = str(e)
            if "DUPLICATE KEY" in error_message:
                raise DuplicateException(f"Duplicate key violation: {error_message}")
            elif "INVALID KEY REFERENCE" in error_message:
                raise ReferenceException(f"Reference error: {error_message}")
            else:
                raise e
            

    def execute_sp_with_tvp(self, sp_name: str, tvp_data: list, tvp_param_name: str, tvp_type_name: str):
        """
        Ejecuta un stored procedure pasando un TVP directamente, sin crear tablas temporales.

        Args:
            sp_name: Nombre del stored procedure (ej: "[RECORD].[sp_BulkUpsert_RECORD_WithErrors]")
            tvp_data: Lista de tuplas con los datos a insertar
            tvp_param_name: Nombre del parámetro TVP del SP (sin @)
            tvp_type_name: Nombre del tipo definido en la base (ej: "RECORD.RecordBatchType")
            tvp_columns: Lista de tuplas (nombre_columna, tipo_pytds, es_nullable)
        """
        try:
            conn = self.get_DB_connection()
            cursor = conn.cursor()

            tvp = pytds.TableValuedParam(type_name=tvp_type_name, rows=tvp_data)
            cursor.callproc(sp_name, {tvp_param_name: tvp})

            results = []
            while True:
                try:
                    results.extend(cursor.fetchall())
                except pytds.ProgrammingError:
                    pass
                if not cursor.nextset():
                    break

            conn.commit()
            return results

        except Exception as e:
            conn.rollback()
            raise Exception(f"Error ejecutando el SP con TVP: {e}")
        
    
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
            
        except Exception as e:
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
                DataBaseSV.__instance = None
            except Exception as e:
                raise Exception(f"Error closing database connection: {e}")

    def __del__(self):
        self.close_connection()
