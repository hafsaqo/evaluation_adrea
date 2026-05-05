import duckdb

con = duckdb.connect("adrea.duckdb")

colonnes = con.execute("DESCRIBE silver.silver_adresses_cleaned").fetchall()
noms_colonnes = [c[0] for c in colonnes]
print("Colonnes :", noms_colonnes)

col_src = "source" if "source" in noms_colonnes else "source_fichier"
col_commune = "libelle_commune" if "libelle_commune" in noms_colonnes else "ville_src"

print("\n=== CATÉGORIE 1 : nom_voie avec chiffres ===")
cat1 = con.execute(f"""
    SELECT adresse_norm, nom_voie, code_postal, {col_src}
    FROM silver.silver_adresses_cleaned
    WHERE REGEXP_MATCHES(nom_voie, '[0-9]')
    LIMIT 5
""").fetchall()
for row in cat1:
    print(f"  {row}")

print("\n=== CATÉGORIE 2 : CP absent de ref_hexasmal ===")
cat2 = con.execute(f"""
    SELECT adresse_norm, code_postal, {col_commune}, {col_src}
    FROM silver.silver_adresses_cleaned s
    WHERE code_postal IS NOT NULL AND code_postal != ''
    AND NOT EXISTS (SELECT 1 FROM bronze.ref_hexasmal h WHERE h.code_postal = s.code_postal)
    LIMIT 5
""").fetchall()
for row in cat2:
    print(f"  {row}")

print("\n=== CATÉGORIE 3 : num_voie vide mais numéro dans adresse_norm ===")
cat3 = con.execute(f"""
    SELECT adresse_norm, num_voie, code_postal, {col_src}
    FROM silver.silver_adresses_cleaned
    WHERE (num_voie IS NULL OR num_voie = '')
    AND REGEXP_MATCHES(adresse_norm, '^[0-9]')
    LIMIT 5
""").fetchall()
for row in cat3:
    print(f"  {row}")

print("\n=== CATÉGORIE 4 : nom_voie avec point ===")
cat4 = con.execute(f"""
    SELECT adresse_norm, nom_voie, code_postal, {col_src}
    FROM silver.silver_adresses_cleaned
    WHERE nom_voie LIKE '%.%'
    LIMIT 5
""").fetchall()
for row in cat4:
    print(f"  {row}")

con.close()
print("\n✅ OK")