#!/usr/bin/env python3
"""
Cross-check Francis Crick Institute datasets from your internal system against OpenAlex.

This script will:
1. Read your CSV file of datasets
2. Search OpenAlex for each dataset using DOI and title
3. Report which ones are found in OpenAlex
4. Generate a detailed comparison report
"""

import pandas as pd
import requests
import time
import json
from urllib.parse import quote

def load_crick_csv(filename):
    """Load the Francis Crick Institute datasets CSV."""
    print("="*80)
    print("LOADING YOUR DATASET CSV")
    print("="*80)
    
    df = pd.read_csv(filename, encoding='utf-8-sig')  # utf-8-sig handles BOM
    
    print(f"\nLoaded {len(df)} datasets from CSV")
    print(f"Columns: {list(df.columns)[:5]}... (showing first 5)")
    
    return df

def search_openalex_by_doi(doi):
    """Search OpenAlex for a dataset by DOI."""
    if pd.isna(doi) or not doi:
        return None
    
    # Clean DOI
    doi = str(doi).strip()
    if not doi.startswith('http'):
        doi = f"https://doi.org/{doi.replace('doi.org/', '').replace('https://', '').replace('http://', '')}"
    
    url = "https://api.openalex.org/works"
    params = {"filter": f"doi:{doi}"}
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        results = data.get('results', [])
        return results[0] if results else None
    except Exception as e:
        print(f"  Error searching by DOI: {e}")
        return None

def search_openalex_by_title(title):
    """Search OpenAlex for a dataset by title."""
    if pd.isna(title) or not title:
        return None
    
    title = str(title).strip()
    if len(title) < 10:  # Skip very short titles
        return None
    
    url = "https://api.openalex.org/works"
    params = {
        "filter": "type:dataset",
        "search": title[:500]  # Limit search query length
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        results = data.get('results', [])
        
        # Check if first result is a good match
        if results:
            result_title = results[0].get('title', '').lower()
            search_title = title.lower()
            
            # Simple fuzzy matching
            if result_title == search_title:
                return results[0]
            elif result_title in search_title or search_title in result_title:
                return results[0]
        
        return None
    except Exception as e:
        print(f"  Error searching by title: {e}")
        return None

def cross_check_datasets(csv_file):
    """Cross-check CSV datasets against OpenAlex."""
    
    # Load CSV
    df = load_crick_csv(csv_file)
    
    print("\n" + "="*80)
    print("CROSS-CHECKING AGAINST OPENALEX")
    print("="*80)
    print("\nThis may take a while - checking each dataset...")
    print("(Being polite to the API with delays between requests)\n")
    
    results = []
    found_count = 0
    not_found_count = 0
    
    for idx, row in df.iterrows():
        dataset_id = row.get('ID', 'Unknown')
        title = row.get('Title', '')
        doi = row.get('DOI', '')
        figshare_doi = row.get('Figshare DOI', '')
        
        print(f"[{idx+1}/{len(df)}] Checking: {title[:60]}...")
        
        # Try DOI first
        openalex_record = None
        match_method = None
        
        if doi and not pd.isna(doi):
            print(f"  Searching by DOI: {doi}")
            openalex_record = search_openalex_by_doi(doi)
            if openalex_record:
                match_method = "DOI"
        
        # Try Figshare DOI if main DOI didn't work
        if not openalex_record and figshare_doi and not pd.isna(figshare_doi):
            print(f"  Searching by Figshare DOI: {figshare_doi}")
            openalex_record = search_openalex_by_doi(figshare_doi)
            if openalex_record:
                match_method = "Figshare DOI"
        
        # Try title search as last resort
        if not openalex_record:
            print(f"  Searching by title...")
            openalex_record = search_openalex_by_title(title)
            if openalex_record:
                match_method = "Title"
        
        # Record results
        if openalex_record:
            found_count += 1
            status = "✅ FOUND"
            openalex_id = openalex_record.get('id', '')
            openalex_title = openalex_record.get('title', '')
            citations = openalex_record.get('cited_by_count', 0)
            pub_year = openalex_record.get('publication_year', '')
            
            print(f"  {status} via {match_method}")
            print(f"  OpenAlex ID: {openalex_id}")
            print(f"  Citations: {citations}")
        else:
            not_found_count += 1
            status = "❌ NOT FOUND"
            openalex_id = ''
            openalex_title = ''
            citations = 0
            pub_year = ''
            match_method = 'N/A'
            
            print(f"  {status}")
        
        results.append({
            'Your_ID': dataset_id,
            'Your_Title': title,
            'Your_DOI': doi,
            'Your_Figshare_DOI': figshare_doi,
            'Status': status,
            'Match_Method': match_method,
            'OpenAlex_ID': openalex_id,
            'OpenAlex_Title': openalex_title,
            'OpenAlex_Citations': citations,
            'OpenAlex_Year': pub_year
        })
        
        print()
        
        # Be polite to the API
        time.sleep(0.3)
    
    # Create results DataFrame
    results_df = pd.DataFrame(results)
    
    # Save detailed results
    results_df.to_csv('openalex_crosscheck_results.csv', index=False)
    
    print("="*80)
    print("CROSS-CHECK COMPLETE")
    print("="*80)
    print(f"\nTotal datasets checked: {len(df)}")
    print(f"✅ Found in OpenAlex: {found_count} ({found_count/len(df)*100:.1f}%)")
    print(f"❌ Not found in OpenAlex: {not_found_count} ({not_found_count/len(df)*100:.1f}%)")
    
    print(f"\nMatch methods breakdown:")
    method_counts = results_df['Match_Method'].value_counts()
    for method, count in method_counts.items():
        if method != 'N/A':
            print(f"  {method}: {count}")
    
    print(f"\n💾 Detailed results saved to: openalex_crosscheck_results.csv")
    
    # Generate summary report
    generate_summary_report(results_df, found_count, not_found_count)
    
    return results_df

def generate_summary_report(results_df, found_count, not_found_count):
    """Generate a human-readable summary report."""
    
    report = f"""
================================================================================
FRANCIS CRICK INSTITUTE DATASETS - OPENALEX CROSS-CHECK REPORT
================================================================================

Date: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}

SUMMARY
-------
Total datasets in your system: {len(results_df)}
Found in OpenAlex: {found_count} ({found_count/len(results_df)*100:.1f}%)
Not found in OpenAlex: {not_found_count} ({not_found_count/len(results_df)*100:.1f}%)

MATCH METHODS
-------------
"""
    
    method_counts = results_df['Match_Method'].value_counts()
    for method, count in method_counts.items():
        if method != 'N/A':
            report += f"{method}: {count} datasets\n"
    
    report += "\n"
    
    # Top cited datasets found in OpenAlex
    found_datasets = results_df[results_df['Status'] == '✅ FOUND'].copy()
    if len(found_datasets) > 0:
        top_cited = found_datasets.nlargest(10, 'OpenAlex_Citations')
        
        report += """
TOP 10 MOST CITED DATASETS (Found in OpenAlex)
-----------------------------------------------
"""
        for idx, row in top_cited.iterrows():
            report += f"\n{row['OpenAlex_Citations']} citations - {row['Your_Title'][:70]}...\n"
            report += f"  OpenAlex: {row['OpenAlex_ID']}\n"
    
    # Datasets not found
    not_found = results_df[results_df['Status'] == '❌ NOT FOUND']
    if len(not_found) > 0:
        report += f"""

DATASETS NOT FOUND IN OPENALEX ({len(not_found)})
--------------------------------------------------
"""
        for idx, row in not_found.head(20).iterrows():
            report += f"\n• {row['Your_Title'][:70]}...\n"
            if row['Your_DOI']:
                report += f"  DOI: {row['Your_DOI']}\n"
    
    report += """

RECOMMENDATIONS
---------------
1. For datasets not found in OpenAlex, check if they have proper DOIs registered
2. Consider depositing missing datasets to repositories indexed by OpenAlex
3. Verify DOI metadata includes proper institutional affiliations
4. Some datasets may be too recent to appear in OpenAlex yet

FILES GENERATED
---------------
• openalex_crosscheck_results.csv - Detailed results with all matches
• openalex_crosscheck_report.txt - This summary report

================================================================================
"""
    
    # Save report
    with open('openalex_crosscheck_report.txt', 'w', encoding='utf-8') as f:
        f.write(report)
    
    print("\n📄 Summary report saved to: openalex_crosscheck_report.txt")
    
    # Print a preview
    print("\n" + "="*80)
    print("REPORT PREVIEW")
    print("="*80)
    print(report[:1000] + "\n...(see full report in openalex_crosscheck_report.txt)")

def main():
    # Look for CSV file in the same directory as the script
    csv_file = "Datasets_ObjectsOnly_Francis_Crick_Institute_20260204.csv"
    
    print("\n🔬 Francis Crick Institute Dataset Cross-Check Tool")
    print("="*80)
    
    # Check if file exists
    import os
    if not os.path.exists(csv_file):
        print(f"\n❌ Error: Cannot find '{csv_file}'")
        print(f"   Please make sure the CSV file is in the same directory as this script.")
        print(f"   Current directory: {os.getcwd()}")
        return
    
    results = cross_check_datasets(csv_file)
    
    print("\n" + "="*80)
    print("NEXT STEPS")
    print("="*80)
    print("""
1. Review 'openalex_crosscheck_results.csv' for detailed matching info
2. Check 'openalex_crosscheck_report.txt' for summary statistics
3. Investigate why datasets weren't found (missing DOIs, not indexed, etc.)
4. Consider the match quality - title matches may need manual verification
    """)

if __name__ == "__main__":
    main()
