from typing import OrderedDict
class DatabaseConnection:
    def db_conn(self):
        pass

    def conn_close(self, conn, cursor):
        pass


class QueryUtils:
    @staticmethod
    def get_table_name_allowed_fields(table_id, cursor):
        """Bu metodun görevi veritabanından tablo adını ve o tablonun altında kulancının görmesi istenen fieldleri dönmektir. """
        
        sql = """
        DUMMY SQL
        """
        cursor.execute(sql, [table_id])
        result = cursor.fetchall()
        t_name = result[0][0]
        col = {row[1]: row[2] for row in result}
        col_ = {t_name: col}
        return col_


    @staticmethod
    def add_column_name(cursor):
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
        result = [OrderedDict(zip(columns, row)) for row in rows]
        return result


class Utils:
    @staticmethod
    def is_date(value):
        try:
            Utils.normalize_date(value)
            return True
        except ValueError:
            return False

    @staticmethod
    def normalize_date_range(value_list):
        if not isinstance(value_list, list) or len(value_list) != 2:
            raise ValueError("BETWEEN operatörü için iki adet tarih girilmelidir.")
        return [Utils.normalize_date(value_list[0]), Utils.normalize_date(value_list[1])]

    @staticmethod
    def normalize_date(date_str):
        possible_formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d",
            "%d.%m.%Y %H:%M:%S",+
            "%d.%m.%Y",
            "%Y/%m/%d %H:%M:%S",
            "%Y/%m/%d",
            "%d-%m-%Y %H:%M:%S",
            "%d-%m-%Y",
        ]
        for fmt in possible_formats:
            try:
                dt = datetime.strptime(date_str, fmt)
                return dt.strftime("%Y-%m-%d %H:%M:%S")
            except Exception as e:
                print(e)
                continue
        raise ValueError("Invalid date format")




class QueryBuilder:
    def __init__(self):
        # Database nesnesini burada initialize edebilirsiniz
        self.db = DatabaseConnection()

    def filter_query_fields_for_prohibited_columns(self, table_id, data, cursor):
        """fitlers jsonundan gelen sorgu yapılamayacak alanları filtreler"""
        filters = data.get('filters')
        prohibited_fields = QueryUtils.get_prohibited_columns(table_id, cursor)
        convinent_datas = []
        prohibited_datas = []
        for filter in filters:
            field_name = f.get("column", "")
            if field_name not in prohibited_fields:
                convinent_datas.append(filter)
            else:
                prohibited_datas.append(filter)
        
        sanitized_fields = [f for f in filters if f.get("column", "") not in prohibited_fields]
        data["filters"] = sanitized_fields
        return data

    def build_queries(self, query_fields):
        conn, cursor = self.db.db_conn()
        name = QueryUtils.get_table_name_allowed_fields(query_fields["table_id"], cursor)  # tablo adı ve altındaki kulancının görmesi istenen fieldleri döner
        table_name = next(iter(name))  # tablo adını alır
        columns_data = next(iter(name.values()))  # tabloya ait kolonları alır
        query_fields = self.filter_query_fields_for_prohibited_columns(query_fields["table_id"], query_fields, cursor)  # fitlers jsonundan gelen sorgu yapılamayacak alanları filtreler
        
        allowed_column_datas = list(columns_data.keys())
        allowed_fields_string = ",".join(str(v) for v in allowed_column_datas)  # dönen sorgu içerisinde gösterilmesi gereken kolonları hazırlar
        
        sql, params = self.build_sql_from_filters(query_fields, table_name, allowed_fields_string)  # gelen jsonu tablo adını alır ve filterslara göre oluşturur
        cursor.execute(sql, params)
        results = QueryUtils.add_column_name(cursor)
        
        self.db.conn_close(conn, cursor)
        return {"data": results, "column_meta": columns_data}

    def build_sql_from_filters(self, payload, table_name, allowed_resonse_columns):
        filters = payload.get("filters", [])
        where_clauses = []
        bind_params = {}

        for idx, f in enumerate(filters):
            column = f["column"]
            operator = f["operator"].strip().upper()
            value = f["value"]
            successor = f.get("successor")
            param_key = f"param{idx}"

            if operator in ("IS", "IS NOT"):
                clause = f"{column} {operator} NULL"

            elif operator == "BETWEEN" and isinstance(value, str):
                s_and_end = value.split("-")
                if len(s_and_end) != 2:
                    return None
                start_date = s_and_end[0].strip()
                end_date = s_and_end[1].strip()
                date_params = [start_date, end_date]
                if all(isinstance(v, str) and Utils.is_date(v) for v in date_params):
                    val1, val2 = Utils.normalize_date_range(date_params)
                    clause = f"{column} BETWEEN TO_DATE(:{param_key}_start, 'YYYY-MM-DD HH24:MI:SS') AND TO_DATE(:{param_key}_end, 'YYYY-MM-DD HH24:MI:SS')"
                    bind_params[f"{param_key}_start"] = val1
                    bind_params[f"{param_key}_end"] = val2
                else:  # bence atmamam lazım
                    clause = f"{column} BETWEEN :{param_key}_start AND :{param_key}_end"
                    bind_params[f"{param_key}_start"] = value[0]
                    bind_params[f"{param_key}_end"] = value[1]

            elif operator in ("IN", "NOT IN") and isinstance(value, list):
                placeholders = []
                for i, v in enumerate(value):
                    sub_key = f"{param_key}_{i}"
                    placeholders.append(f":{sub_key}")
                    bind_params[sub_key] = v
                clause = f"{column} {operator} ({', '.join(placeholders)})"

            elif operator in (">", "<", ">=", "<=", "=", "!=", "<>"):
                if isinstance(value, str) and Utils.is_date(value):  # zaman için
                    norm_val = Utils.normalize_date(value)
                    clause = f"{column} {operator} TO_DATE(:{param_key}, 'YYYY-MM-DD HH24:MI:SS')"
                    bind_params[param_key] = norm_val
                elif isinstance(value, str) and "*" in value:  # wildcard like sorgusu için
                    replace = value.replace('*', '%')
                    clause = f"{column} LIKE :{param_key}"
                    bind_params[param_key] = replace
                else:  # düz number karşılaştırmaları
                    clause = f"{column} {operator} :{param_key}"
                    bind_params[param_key] = value

            elif operator == "NOT LIKE":
                clause = f"{column} NOT LIKE :{param_key}"
                bind_params[param_key] = value

            elif operator == "REGEXP_LIKE":
                clause = f"REGEXP_LIKE({column}, :{param_key})"
                bind_params[param_key] = value
            else:
                clause = f"{column} {operator} :{param_key}"
                bind_params[param_key] = value

            where_clauses.append(clause)
            if successor and idx < len(filters) - 1:
                where_clauses.append(successor)

        sql = f"SELECT {allowed_resonse_columns} FROM {table_name} WHERE " + " ".join(where_clauses)
        print(sql)
        return sql, bind_params