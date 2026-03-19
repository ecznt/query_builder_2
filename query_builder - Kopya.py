def query_only(self, query_fields):
 conn, cursor = self.db.db_conn()
 name = QueryUtils.get_table_name_allowed_fields(query_fields["table_id"],
 cursor) # tablo adı ve altındaki kulancının görmesi istenen fieldleri döner
 table_name = next(iter(name)) # tablo adını alır
 columns_data = next(iter(name.values())) # tabloya ait kolonları alır
 query_fields = self.filter_query_fields_for_prohibited_columns(query_fields["table_id"], query_fields,
 cursor) # fitlers jsonundan gelen sorgu yapılamayacak alanları filtreler
 allowed_column_datas = list(columns_data.keys())
 allowed_fields_string = ",".join(
 str(v) for v in allowed_column_datas) # dönen sorgu içerisinde gösterilmesi gereken kolonları hazırlar
 sql, params = self.build_sql_from_filters(query_fields, table_name,
 allowed_fields_string) # gelen jsonu tablo adını alır ve filterslara göre oluşturur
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
 else: # bence atmamam lazım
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
 if isinstance(value, str) and Utils.is_date(value): # zaman için
 norm_val = Utils.normalize_date(value)
 clause = f"{column} {operator} TO_DATE(:{param_key}, 'YYYY-MM-DD HH24:MI:SS')"
 bind_params[param_key] = norm_val
 elif isinstance(value, str) and "*" in value: # wildcard like sorgusu için
 replace = value.replace('*', '%')
 clause = f"{column} LIKE :{param_key}"
 bind_params[param_key] = replace
 else: # düz number karşılaştırmaları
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