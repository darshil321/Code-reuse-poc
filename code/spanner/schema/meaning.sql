CREATE VECTOR INDEX functions_by_code ON functions(code)
  STORING (repo, lang) OPTIONS (distance_type = 'DOT_PRODUCT');

CREATE VECTOR INDEX functions_by_about ON functions(about)
  STORING (repo, lang) OPTIONS (distance_type = 'DOT_PRODUCT');
