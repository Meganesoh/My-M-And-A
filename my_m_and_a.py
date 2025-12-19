import pandas as pd
from io import StringIO
import my_ds_babel


def my_m_and_a(content_database_1, content_database_2, content_database_3):
    """
    Merge three CSV contents into a single customers table, push to SQL,
    and return the merged DataFrame (pour les tests).
    """

    # Read CSV directly

    df_1 = pd.read_csv(content_database_1)
    df_2 = pd.read_csv(content_database_2, sep=";", header=None)
    df_3_raw = pd.read_csv(content_database_3)

    # ----------------------
    # Cleaning df_1
    # ----------------------

    df_1.columns = df_1.columns.str.lower()
    if 'username' in df_1.columns:
        df_1 = df_1.drop(columns=['username'])

    # ----------------------
    # Cleaning df_2
    # ----------------------

    df_2.columns = ["age", "city", "gender", "name", "email"]
    # Split the name into firstname and lastname
    df_2["name"] = df_2["name"].str.replace(r"[^a-zA-Z0-9\s]", "", regex=True).str.strip()
    df_2[['firstname', 'lastname']] = df_2['name'].str.split(pat=" ", n=1, expand=True)
    df_2 = df_2.drop(columns=["name"])

    # ----------------------
    # Cleaning df_3
    # ----------------------

    df_3 = pd.DataFrame()
    split_cols = df_3_raw.iloc[:, 0].apply(lambda x: str(x).split('\t'))
    #Take the value of the first column to cut it into a list and extract the values ​​to assign to the other columns
    df_3["gender"] = split_cols.apply(lambda x: x[0].split("_")[-1])
    df_3["name"] = split_cols.apply(lambda x: x[1].split("_")[-1])
    df_3["email"] = split_cols.apply(lambda x: x[2].split("_")[-1])
    df_3["age"] = split_cols.apply(lambda x: ''.join(filter(str.isdigit, x[3])))
    df_3["city"] = split_cols.apply(lambda x: x[4].split("_")[-1])
    df_3["country"] = split_cols.apply(lambda x: x[-1].split("_")[-1])
    # Split the name into firstname and lastname
    df_3["name"] = df_3["name"].str.replace(r"[^a-zA-Z0-9\s]", "", regex=True).str.strip()
    df_3[['firstname', 'lastname']] = df_3['name'].str.split(pat=" ", n=1, expand=True)
    df_3 = df_3.drop(columns=["name"])

    # ----------------------
    # Final standardization
    # ----------------------

    # Create missing columns with empty value
    final_columns = ["gender", "firstname", "lastname", "email", "age", "city", "country", "created_at", "referral"]
    for df in [df_1, df_2, df_3]:
        for col in final_columns:
            if col not in df.columns:
                df[col] = ""
                
    #Merge dataframes
    merged_df = pd.concat([df_1[final_columns], df_2[final_columns], df_3[final_columns]], ignore_index=True)


    # Gender -Must be 'Female' or 'Male'
    merged_df["gender"] = (
        merged_df["gender"]
        .replace({"M": "Male", "F": "Female", "1": "Male", "0": "Female"})
        .str.title()
        .replace({"": "Male"})  # Set  Default value
    )
    
    # City - must be in title case
    merged_df["city"] = merged_df["city"].astype(str).str.title()
    
    # Age - must be string
    merged_df["age"] = merged_df["age"].fillna('').astype(str)
    
    # First and last name - clean up "string_" and other artifacts
    merged_df["firstname"] = (
        merged_df["firstname"]
        .astype(str)
        .str.replace('"', '', regex=False)
        .str.replace('string_', '', regex=False)
        .str.strip()
    )
    
    merged_df["lastname"] = (
        merged_df["lastname"]
        .astype(str)
        .str.replace('"', '', regex=False)
        .str.replace('string_', '', regex=False)
        .str.strip()
    )

    # Renaming Columns in pascalcase 
    column_mapping = {
        'gender': 'Gender',
        'firstname': 'FirstName', 
        'lastname': 'LastName',
        'email': 'Email',
        'age': 'Age',
        'city': 'City',
        'country': 'Country',
        'created_at': 'Created_At',
        'referral': 'Referral'
    }
    merged_df = merged_df.rename(columns=column_mapping)

    # Convert to CSV for csv_to_sql
    merged_csv = merged_df.to_csv(index=False)

    return merged_df


if __name__ == "__main__":
    with open("only_wood_customer_us_1.csv") as f1, \
         open("only_wood_customer_us_2.csv") as f2, \
         open("only_wood_customer_us_3.csv") as f3:
        
        merged_df = my_m_and_a(f1, f2, f3)
        merged_csv = merged_df.to_csv(index=False)
        my_ds_babel.csv_to_sql(StringIO(merged_csv), "plastic_free_boutique.sql", "customers")
