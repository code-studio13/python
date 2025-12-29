#!/usr/bin/env python3
"""
Data Loader for Vaccination Database
Loads cleaned vaccination data from Excel files into MySQL database
"""

import pandas as pd
import pymysql
import os
from dotenv import load_dotenv
import sys
from datetime import datetime

# Load environment variables
load_dotenv()

class VaccinationDataLoader:
    """Load vaccination data from Excel files into MySQL database"""
    
    def __init__(self, data_path='.'):
        """Initialize data loader with data directory path"""
        self.data_path = data_path
        self.connection = None
        self.cursor = None
        
        # File paths
        self.coverage_file = f'{data_path}/coverage-data.xlsx'
        self.incidence_file = f'{data_path}/incidence-rate-data.xlsx'
        self.cases_file = f'{data_path}/reported-cases-data.xlsx'
        self.intro_file = f'{data_path}/vaccine-introduction-data.xlsx'
        self.schedule_file = f'{data_path}/vaccine-schedule-data.xlsx'
    
    def connect_to_database(self):
        """Establish connection to MySQL database"""
        try:
            print(f"Connecting to MySQL ({os.getenv('DB_USER')}@localhost)...")
            self.connection = pymysql.connect(
                host=os.getenv('DB_HOST', 'localhost'),
                database=os.getenv('DB_NAME', 'vaccination_db'),
                user=os.getenv('DB_USER', 'root'),
                password=os.getenv('DB_PASSWORD', ''),
                charset='utf8mb4',
                cursorclass=pymysql.cursors.Cursor,
                autocommit=False
            )
            
            if self.connection.open:
                self.cursor = self.connection.cursor()
                print("[OK] Connected to MySQL Server")
                self.cursor.execute("SELECT DATABASE();")
                record = self.cursor.fetchone()
                print(f"[OK] Connected to database: {record[0]}\n")
                return True
        except Exception as e:
            print(f"[ERROR] Error connecting to MySQL: {e}")
            if "Authentication plugin" in str(e) or "caching_sha2_password" in str(e):
                print("\n[FIX] MySQL authentication issue detected!")
                print("Make sure you installed 'cryptography' package: pip install cryptography")
                print("Or run fix_mysql_auth.sql in MySQL Workbench.\n")
            return False
    
    def close_connection(self):
        """Close database connection"""
        if self.connection and self.connection.open:
            self.cursor.close()
            self.connection.close()
            print("[OK] MySQL connection closed")
    
    def load_dimensions_from_data(self):
        """Extract and load dimension tables from Excel files"""
        print("="*70)
        print("LOADING DIMENSION TABLES")
        print("="*70)
        
        # Load Excel files
        print("\nLoading Excel files...")
        try:
            coverage_df = pd.read_excel(self.coverage_file)
            incidence_df = pd.read_excel(self.incidence_file)
            cases_df = pd.read_excel(self.cases_file)
            intro_df = pd.read_excel(self.intro_file)
            schedule_df = pd.read_excel(self.schedule_file)
            
            # Convert column names to lowercase
            coverage_df.columns = coverage_df.columns.str.lower()
            incidence_df.columns = incidence_df.columns.str.lower()
            cases_df.columns = cases_df.columns.str.lower()
            intro_df.columns = intro_df.columns.str.lower()
            schedule_df.columns = schedule_df.columns.str.lower()
            
            print("[OK] All Excel files loaded successfully\n")
        except Exception as e:
            print(f"[ERROR] Error loading Excel files: {e}")
            return False
        
        # 1. Load Countries dimension
        print("Loading dim_countries...")
        try:
            # Extract unique countries from intro_df
            countries = intro_df[['countryname', 'iso_3_code', 'who_region']].drop_duplicates()
            countries = countries.dropna(subset=['iso_3_code'])
            
            insert_query = """
                INSERT IGNORE INTO dim_countries (country_name, country_code, who_region)
                VALUES (%s, %s, %s)
            """
            
            for _, row in countries.iterrows():
                self.cursor.execute(insert_query, (
                    row['countryname'],
                    row['iso_3_code'],
                    row['who_region']
                ))
            
            self.connection.commit()
            print(f"[OK] Loaded {len(countries)} countries")
        except Exception as e:
            print(f"[ERROR] Error loading countries: {e}")
            self.connection.rollback()
        
        # 2. Load Vaccines dimension
        print("Loading dim_vaccines...")
        try:
            # Extract unique vaccines from coverage_df and intro_df
            vaccines_coverage = coverage_df[['antigen_description']].drop_duplicates() if 'antigen_description' in coverage_df.columns else pd.DataFrame()
            # intro_df uses 'description' column
            vaccines_intro = intro_df[['description']].drop_duplicates() if 'description' in intro_df.columns else pd.DataFrame()
            
            # Combine and create vaccine codes
            all_vaccines = set()
            if not vaccines_coverage.empty:
                all_vaccines.update(vaccines_coverage['antigen_description'].dropna().unique())
            if not vaccines_intro.empty:
                all_vaccines.update(vaccines_intro['description'].dropna().unique())
            
            insert_query = """
                INSERT IGNORE INTO dim_vaccines (vaccine_code, vaccine_description)
                VALUES (%s, %s)
            """
            
            for vaccine_name in all_vaccines:
                # Create code from description (first 20 chars, uppercase, no spaces)
                vaccine_code = vaccine_name[:20].upper().replace(' ', '_').replace('-', '_')
                self.cursor.execute(insert_query, (vaccine_code, vaccine_name))
            
            self.connection.commit()
            print(f"[OK] Loaded {len(all_vaccines)} vaccines")
        except Exception as e:
            print(f"[ERROR] Error loading vaccines: {e}")
            self.connection.rollback()
        
        # 3. Load Diseases dimension
        print("Loading dim_diseases...")
        try:
            # Extract unique diseases from incidence and cases dataframes
            diseases = set()
            if 'disease_description' in incidence_df.columns:
                diseases.update(incidence_df['disease_description'].dropna().unique())
            if 'disease_description' in cases_df.columns:
                diseases.update(cases_df['disease_description'].dropna().unique())
            
            insert_query = """
                INSERT IGNORE INTO dim_diseases (disease_code, disease_description)
                VALUES (%s, %s)
            """
            
            for disease_name in diseases:
                # Create code from description
                disease_code = disease_name[:20].upper().replace(' ', '_').replace('-', '_')
                self.cursor.execute(insert_query, (disease_code, disease_name))
            
            self.connection.commit()
            print(f"[OK] Loaded {len(diseases)} diseases")
        except Exception as e:
            print(f"[ERROR] Error loading diseases: {e}")
            self.connection.rollback()
        
        # 4. Time dimension is pre-populated by schema
        print("[OK] Time dimension already populated by schema\n")
        
        return True
    
    def get_foreign_key_maps(self):
        """Create mapping dictionaries for foreign keys"""
        maps = {}
        
        # Country map
        self.cursor.execute("SELECT country_id, country_name, country_code FROM dim_countries")
        countries = self.cursor.fetchall()
        maps['country_by_name'] = {row[1]: row[0] for row in countries}
        maps['country_by_code'] = {row[2]: row[0] for row in countries}
        
        # Vaccine map
        self.cursor.execute("SELECT vaccine_id, vaccine_description FROM dim_vaccines")
        vaccines = self.cursor.fetchall()
        maps['vaccine'] = {row[1]: row[0] for row in vaccines}
        
        # Disease map
        self.cursor.execute("SELECT disease_id, disease_description FROM dim_diseases")
        diseases = self.cursor.fetchall()
        maps['disease'] = {row[1]: row[0] for row in diseases}
        
        # Time map (by year)
        self.cursor.execute("SELECT time_id, year FROM dim_time")
        times = self.cursor.fetchall()
        maps['time'] = {row[1]: row[0] for row in times}
        
        return maps
    
    def load_fact_coverage(self, maps):
        """Load vaccination coverage fact table"""
        print("="*70)
        print("LOADING FACT TABLE: Coverage")
        print("="*70)
        
        try:
            # Load coverage data
            df = pd.read_excel(self.coverage_file)
            df.columns = df.columns.str.lower()
            
            print(f"Total records in Excel: {len(df)}")
            
            # Clear existing data
            self.cursor.execute("DELETE FROM fact_coverage")
            self.connection.commit()
            
            insert_query = """
                INSERT INTO fact_coverage 
                (country_id, vaccine_id, time_id, target_number, doses_administered, coverage_percentage)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            
            inserted = 0
            skipped = 0
            
            for idx, row in df.iterrows():
                try:
                    # Get foreign keys
                    country_id = None
                    if 'name' in row and pd.notna(row['name']):
                        country_id = maps['country_by_name'].get(row['name'])
                    elif 'code' in row and pd.notna(row['code']):
                        country_id = maps['country_by_code'].get(row['code'])
                    
                    vaccine_id = maps['vaccine'].get(row.get('antigen_description')) if 'antigen_description' in row else None
                    time_id = maps['time'].get(int(row['year'])) if 'year' in row and pd.notna(row['year']) else None
                    
                    if not all([country_id, vaccine_id, time_id]):
                        skipped += 1
                        continue
                    
                    # Extract values
                    target = int(row.get('target_number', 0)) if pd.notna(row.get('target_number')) else 0
                    doses = int(row.get('doses_administered', 0)) if pd.notna(row.get('doses_administered')) else 0
                    coverage = float(row.get('coverage', 0)) if pd.notna(row.get('coverage')) else 0.0
                    
                    self.cursor.execute(insert_query, (
                        country_id, vaccine_id, time_id, target, doses, coverage
                    ))
                    inserted += 1
                    
                    # Commit in batches
                    if inserted % 1000 == 0:
                        self.connection.commit()
                        print(f"  Processed {inserted} records...", end='\r')
                
                except Exception as e:
                    skipped += 1
                    continue
            
            self.connection.commit()
            print(f"\n[OK] Loaded {inserted} coverage records (skipped {skipped})\n")
            
        except Exception as e:
            print(f"[ERROR] Error loading coverage data: {e}")
            self.connection.rollback()
    
    def load_fact_incidence(self, maps):
        """Load disease incidence fact table"""
        print("="*70)
        print("LOADING FACT TABLE: Incidence")
        print("="*70)
        
        try:
            df = pd.read_excel(self.incidence_file)
            df.columns = df.columns.str.lower()
            
            print(f"Total records in Excel: {len(df)}")
            
            # Clear existing data
            self.cursor.execute("DELETE FROM fact_incidence")
            self.connection.commit()
            
            insert_query = """
                INSERT INTO fact_incidence 
                (country_id, disease_id, time_id, incidence_rate)
                VALUES (%s, %s, %s, %s)
            """
            
            inserted = 0
            skipped = 0
            
            for idx, row in df.iterrows():
                try:
                    country_id = None
                    if 'name' in row and pd.notna(row['name']):
                        country_id = maps['country_by_name'].get(row['name'])
                    elif 'code' in row and pd.notna(row['code']):
                        country_id = maps['country_by_code'].get(row['code'])
                    
                    disease_id = maps['disease'].get(row.get('disease_description')) if 'disease_description' in row else None
                    time_id = maps['time'].get(int(row['year'])) if 'year' in row and pd.notna(row['year']) else None
                    
                    if not all([country_id, disease_id, time_id]):
                        skipped += 1
                        continue
                    
                    incidence_rate = float(row.get('incidence_rate', 0)) if pd.notna(row.get('incidence_rate')) else 0.0
                    
                    self.cursor.execute(insert_query, (
                        country_id, disease_id, time_id, incidence_rate
                    ))
                    inserted += 1
                    
                    if inserted % 1000 == 0:
                        self.connection.commit()
                        print(f"  Processed {inserted} records...", end='\r')
                
                except Exception as e:
                    skipped += 1
                    continue
            
            self.connection.commit()
            print(f"\n[OK] Loaded {inserted} incidence records (skipped {skipped})\n")
            
        except Exception as e:
            print(f"[ERROR] Error loading incidence data: {e}")
            self.connection.rollback()
    
    def load_fact_cases(self, maps):
        """Load reported cases fact table"""
        print("="*70)
        print("LOADING FACT TABLE: Cases")
        print("="*70)
        
        try:
            df = pd.read_excel(self.cases_file)
            df.columns = df.columns.str.lower()
            
            print(f"Total records in Excel: {len(df)}")
            
            # Clear existing data
            self.cursor.execute("DELETE FROM fact_cases")
            self.connection.commit()
            
            insert_query = """
                INSERT INTO fact_cases 
                (country_id, disease_id, time_id, reported_cases)
                VALUES (%s, %s, %s, %s)
            """
            
            inserted = 0
            skipped = 0
            
            for idx, row in df.iterrows():
                try:
                    country_id = None
                    if 'name' in row and pd.notna(row['name']):
                        country_id = maps['country_by_name'].get(row['name'])
                    elif 'code' in row and pd.notna(row['code']):
                        country_id = maps['country_by_code'].get(row['code'])
                    
                    disease_id = maps['disease'].get(row.get('disease_description')) if 'disease_description' in row else None
                    time_id = maps['time'].get(int(row['year'])) if 'year' in row and pd.notna(row['year']) else None
                    
                    if not all([country_id, disease_id, time_id]):
                        skipped += 1
                        continue
                    
                    cases = int(row.get('cases', 0)) if pd.notna(row.get('cases')) else 0
                    
                    self.cursor.execute(insert_query, (
                        country_id, disease_id, time_id, cases
                    ))
                    inserted += 1
                    
                    if inserted % 1000 == 0:
                        self.connection.commit()
                        print(f"  Processed {inserted} records...", end='\r')
                
                except Exception as e:
                    skipped += 1
                    continue
            
            self.connection.commit()
            print(f"\n[OK] Loaded {inserted} cases records (skipped {skipped})\n")
            
        except Exception as e:
            print(f"[ERROR] Error loading cases data: {e}")
            self.connection.rollback()
    
    def load_fact_introduction(self, maps):
        """Load vaccine introduction fact table"""
        print("="*70)
        print("LOADING FACT TABLE: Vaccine Introduction")
        print("="*70)
        
        try:
            df = pd.read_excel(self.intro_file)
            df.columns = df.columns.str.lower()
            
            print(f"Total records in Excel: {len(df)}")
            
            # Clear existing data
            self.cursor.execute("DELETE FROM fact_vaccine_introduction")
            self.connection.commit()
            
            insert_query = """
                INSERT INTO fact_vaccine_introduction 
                (country_id, vaccine_id, time_id, intro_status)
                VALUES (%s, %s, %s, %s)
            """
            
            inserted = 0
            skipped = 0
            
            for idx, row in df.iterrows():
                try:
                    country_id = None
                    if 'countryname' in row and pd.notna(row['countryname']):
                        country_id = maps['country_by_name'].get(row['countryname'])
                    elif 'iso_3_code' in row and pd.notna(row['iso_3_code']):
                        country_id = maps['country_by_code'].get(row['iso_3_code'])
                    
                    # intro_df uses 'description' for vaccine
                    vaccine_id = maps['vaccine'].get(row.get('description')) if 'description' in row else None
                    time_id = maps['time'].get(int(row['year'])) if 'year' in row and pd.notna(row['year']) else None
                    
                    if not all([country_id, vaccine_id, time_id]):
                        skipped += 1
                        continue
                    
                    intro_status = str(row.get('intro', 'No')) if pd.notna(row.get('intro')) else 'No'
                    
                    self.cursor.execute(insert_query, (
                        country_id, vaccine_id, time_id, intro_status
                    ))
                    inserted += 1
                    
                    if inserted % 1000 == 0:
                        self.connection.commit()
                        print(f"  Processed {inserted} records...", end='\r')
                
                except Exception as e:
                    skipped += 1
                    continue
            
            self.connection.commit()
            print(f"\n[OK] Loaded {inserted} introduction records (skipped {skipped})\n")
            
        except Exception as e:
            print(f"[ERROR] Error loading introduction data: {e}")
            self.connection.rollback()
    
    def load_fact_schedule(self, maps):
        """Load vaccine schedule fact table"""
        print("="*70)
        print("LOADING FACT TABLE: Vaccine Schedule")
        print("="*70)
        
        try:
            df = pd.read_excel(self.schedule_file)
            df.columns = df.columns.str.lower()
            
            print(f"Total records in Excel: {len(df)}")
            
            # Clear existing data
            self.cursor.execute("DELETE FROM fact_vaccine_schedule")
            self.connection.commit()
            
            insert_query = """
                INSERT INTO fact_vaccine_schedule 
                (country_id, vaccine_id, time_id, schedule_round, geo_area, target_age_group)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            
            inserted = 0
            skipped = 0
            
            for idx, row in df.iterrows():
                try:
                    country_id = None
                    if 'countryname' in row and pd.notna(row['countryname']):
                        country_id = maps['country_by_name'].get(row['countryname'])
                    elif 'iso_3_code' in row and pd.notna(row['iso_3_code']):
                        country_id = maps['country_by_code'].get(row['iso_3_code'])
                    elif 'code' in row and pd.notna(row['code']):
                         country_id = maps['country_by_code'].get(row['code'])

                    # schedule data uses 'vaccine_description'
                    vaccine_id = maps['vaccine'].get(row.get('vaccine_description')) if 'vaccine_description' in row else None
                    time_id = maps['time'].get(int(row['year'])) if 'year' in row and pd.notna(row['year']) else None
                    
                    if not all([country_id, vaccine_id, time_id]):
                        skipped += 1
                        continue
                    
                    schedule_round = str(row.get('schedulerounds', '')) if pd.notna(row.get('schedulerounds')) else None
                    geo_area = str(row.get('geoarea', '')) if pd.notna(row.get('geoarea')) else None
                    # Use ageadministered for target_age called 'ageadministered' in file
                    target_age = str(row.get('ageadministered', '')) if pd.notna(row.get('ageadministered')) else None
                    
                    self.cursor.execute(insert_query, (
                        country_id, vaccine_id, time_id, schedule_round, geo_area, target_age
                    ))
                    inserted += 1
                    
                    if inserted % 1000 == 0:
                        self.connection.commit()
                        print(f"  Processed {inserted} records...", end='\r')
                
                except Exception as e:
                    skipped += 1
                    continue
            
            self.connection.commit()
            print(f"\n[OK] Loaded {inserted} schedule records (skipped {skipped})\n")
            
        except Exception as e:
            print(f"[ERROR] Error loading schedule data: {e}")
            self.connection.rollback()
    
    def print_summary(self):
        """Print summary of loaded data"""
        print("="*70)
        print("DATA LOAD SUMMARY")
        print("="*70)
        
        tables = [
            'dim_countries', 'dim_vaccines', 'dim_diseases', 'dim_time',
            'fact_coverage', 'fact_incidence', 'fact_cases',
            'fact_vaccine_introduction', 'fact_vaccine_schedule'
        ]
        
        print("\nRow counts by table:")
        for table in tables:
            self.cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = self.cursor.fetchone()[0]
            print(f"  {table:30s}: {count:>10,} rows")
        
        print("\n" + "="*70)
        print("[OK] DATA LOAD COMPLETED SUCCESSFULLY")
        print("="*70)
    
    def run(self):
        """Execute complete data loading process"""
        print("\n" + "="*70)
        print("VACCINATION DATABASE DATA LOADER")
        print("="*70)
        print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        # Connect to database
        if not self.connect_to_database():
            return False
        
        try:
            # Load dimension tables
            if not self.load_dimensions_from_data():
                return False
            
            # Get foreign key mappings
            print("Creating foreign key mappings...")
            maps = self.get_foreign_key_maps()
            print(f"[OK] Mapped {len(maps['country_by_name'])} countries, {len(maps['vaccine'])} vaccines, "
                  f"{len(maps['disease'])} diseases, {len(maps['time'])} time periods\n")
            
            # Load fact tables
            self.load_fact_coverage(maps)
            self.load_fact_incidence(maps)
            self.load_fact_cases(maps)
            self.load_fact_introduction(maps)
            self.load_fact_schedule(maps)
            
            # Print summary
            self.print_summary()
            
            return True
            
        except Exception as e:
            print(f"\n[ERROR] Error during data load: {e}")
            return False
        
        finally:
            self.close_connection()
            print(f"\nEnd time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Load vaccination data into MySQL database')
    parser.add_argument('--path', default='.', help='Path to directory containing Excel files')
    parser.add_argument('--test-connection', action='store_true', help='Test database connection only')
    
    args = parser.parse_args()
    
    loader = VaccinationDataLoader(args.path)
    
    if args.test_connection:
        print("Testing database connection...")
        if loader.connect_to_database():
            print("\n[OK] Connection test successful!")
            loader.close_connection()
            return 0
        else:
            print("\n[ERROR] Connection test failed!")
            return 1
    else:
        success = loader.run()
        return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())

