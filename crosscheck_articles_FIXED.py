#!/usr/bin/env python3
"""
Cross-check Francis Crick Institute journal articles from your internal system against OpenAlex.
FIXED VERSION - handles None values properly
"""

import pandas as pd
import requests
import time
import json

def load_crick_articles_csv(filename):
    """Load the Francis Crick Institute articles CSV."""
    print("="*80)
    print("LOADING YOUR ARTICLES CSV")
    print("="*80)
    
    import os
    if not os.path.exists(filename):
        print(f"\n❌ Error: Cannot find '{filename}'")
        print(f"   Please make sure the CSV file is in the same directory as this script.")
        print(f"   Current directory: {os.getcwd()}")
        return None
    
    df = pd.read_csv(filename, encoding='utf-8-sig')
    
    print(f"\nLoaded {len(df)} articles from CSV")
    print(f"Columns found: {list(df.columns)[:10]}... (showing first 10)")
    
    return df

def search_openalex_by_doi(doi):
    """Search OpenAlex for an article by DOI."""
    if pd.isna(doi) or not doi or doi == '':
        return None
    
    doi = str(doi).strip()
    if not doi:
        return None
    
    doi = doi.replace('doi.org/', '').replace('https://', '').replace('http://', '').replace('dx.doi.org/', '')
    
    url = "https://api.openalex.org/works"
    params = {"filter": f"doi:https://doi.org/{doi}"}
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        results = data.get('results', [])
        return results[0] if results else None
    except Exception as e:
        return None

def search_openalex_by_pmid(pmid):
    """Search OpenAlex for an article by PubMed ID."""
    if pd.isna(pmid) or not pmid or pmid == '':
        return None
    
    pmid = str(pmid).strip()
    if not pmid:
        return None
    
    pmid = ''.join(filter(str.isdigit, pmid))
    if not pmid:
        return None
    
    url = "https://api.openalex.org/works"
    params = {"filter": f"pmid:{pmid}"}
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        results = data.get('results', [])
        return results[0] if results else None
    except Exception as e:
        return None

def search_openalex_by_title(title):
    """Search OpenAlex for an article by title."""
    if pd.isna(title) or not title or title == '':
        return None
    
    title = str(title).strip()
    if len(title) < 10:
        return None
    
    url = "https://api.openalex.org/works"
    params = {
        "filter": "type:article",
        "search": title[:500]
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        results = data.get('results', [])
        
        if results:
            result_title = results[0].get('title', '').lower()
            search_title = title.lower()
            
            if result_title == search_title or result_title in search_title or search_title in result_title:
                return results[0]
        
        return None
    except Exception as e:
        return None

def check_crick_affiliation(openalex_record):
    """Check if the OpenAlex record has Francis Crick Institute affiliation."""
    
    # UPDATE THIS with the correct ROR ID from https://ror.org/search
    crick_ror = "REPLACE_WITH_CORRECT_CRICK_ROR"
    
    if not openalex_record:
        return False, []
    
    authorships = openalex_record.get('authorships', [])
    if not authorships:
        return False, []
    
    crick_institutions = []
    
    for authorship in authorships:
        if not authorship:
            continue
            
        institutions = authorship.get('institutions', [])
        if not institutions:
            continue
            
        for inst in institutions:
            if not inst:
                continue
                
            inst_ror = inst.get('ror', '') or ''  # Handle None
            inst_name = inst.get('display_name', '') or ''  # Handle None
            
            # Check by ROR ID or by name
            if (crick_ror and crick_ror in inst_ror) or 'francis crick' in inst_name.lower():
                if inst_name and inst_name not in crick_institutions:
                    crick_institutions.append(inst_name)
    
    return len(crick_institutions) > 0, crick_institutions

def cross_check_articles(csv_file):
    """Cross-check CSV articles against OpenAlex."""
    
    df = load_crick_articles_csv(csv_file)
    
    if df is None:
        return None
    
    print("\n" + "="*80)
    print("CROSS-CHECKING AGAINST OPENALEX")
    print("="*80)
    print("\nThis may take a while - checking each article...")
    print("(Being polite to the API with delays between requests)\n")
    
    # Try to identify relevant columns
    possible_doi_cols = ['DOI', 'doi', 'Digital Object Identifier']
    possible_pmid_cols = ['PMID', 'PubMed ID', 'Pubmed ID', 'pmid']
    possible_title_cols = ['Title', 'title', 'Article Title']
    
    doi_col = next((col for col in possible_doi_cols if col in df.columns), None)
    pmid_col = next((col for col in possible_pmid_cols if col in df.columns), None)
    title_col = next((col for col in possible_title_cols if col in df.columns), None)
    
    print(f"Using columns: DOI='{doi_col}', PMID='{pmid_col}', Title='{title_col}'")
    
    if not any([doi_col, pmid_col, title_col]):
        print("\n❌ Error: Could not identify DOI, PMID, or Title columns")
        print(f"   Available columns: {list(df.columns)}")
        return None
    
    results = []
    found_count = 0
    not_found_count = 0
    has_crick_count = 0
    
    for idx, row in df.iterrows():
        # Extract identifiers - handle None/NaN properly
        doi = row.get(doi_col, '') if doi_col else ''
        pmid = row.get(pmid_col, '') if pmid_col else ''
        title = row.get(title_col, '') if title_col else ''
        
        # Convert None to empty string
        doi = '' if pd.isna(doi) else str(doi)
        pmid = '' if pd.isna(pmid) else str(pmid)
        title = '' if pd.isna(title) else str(title)
        
        print(f"[{idx+1}/{len(df)}] Checking: {title[:60] if title else 'No title'}...")
        
        # Try multiple search strategies
        openalex_record = None
        match_method = None
        
        # 1. Try DOI
        if doi:
            print(f"  Searching by DOI: {doi}")
            openalex_record = search_openalex_by_doi(doi)
            if openalex_record:
                match_method = "DOI"
        
        # 2. Try PMID
        if not openalex_record and pmid:
            print(f"  Searching by PMID: {pmid}")
            openalex_record = search_openalex_by_pmid(pmid)
            if openalex_record:
                match_method = "PMID"
        
        # 3. Try title
        if not openalex_record and title:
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
            
            oa_info = openalex_record.get('open_access', {})
            oa_status = oa_info.get('oa_status', 'closed') if oa_info else 'closed'
            
            # Check Crick affiliation
            has_crick, crick_insts = check_crick_affiliation(openalex_record)
            if has_crick:
                has_crick_count += 1
                crick_status = "✅ Has Crick"
            else:
                crick_status = "❌ No Crick"
            
            print(f"  {status} via {match_method}")
            print(f"  OpenAlex ID: {openalex_id}")
            print(f"  Citations: {citations}")
            print(f"  Affiliation: {crick_status}")
        else:
            not_found_count += 1
            status = "❌ NOT FOUND"
            openalex_id = ''
            openalex_title = ''
            citations = 0
            pub_year = ''
            oa_status = ''
            match_method = 'N/A'
            has_crick = False
            crick_insts = []
            crick_status = "N/A"
            
            print(f"  {status}")
        
        results.append({
            'Your_Title': title,
            'Your_DOI': doi,
            'Your_PMID': pmid,
            'Status': status,
            'Match_Method': match_method,
            'OpenAlex_ID': openalex_id,
            'OpenAlex_Title': openalex_title,
            'OpenAlex_Citations': citations,
            'OpenAlex_Year': pub_year,
            'OpenAlex_OA_Status': oa_status,
            'Has_Crick_Affiliation': crick_status,
            'Crick_Institutions': ', '.join(crick_insts) if crick_insts else ''
        })
        
        print()
        time.sleep(0.3)
    
    # Create results DataFrame
    results_df = pd.DataFrame(results)
    
    # Save detailed results
    results_df.to_csv('openalex_articles_crosscheck_results.csv', index=False)
    
    print("="*80)
    print("CROSS-CHECK COMPLETE")
    print("="*80)
    print(f"\nTotal articles checked: {len(df)}")
    print(f"✅ Found in OpenAlex: {found_count} ({found_count/len(df)*100:.1f}%)")
    print(f"❌ Not found in OpenAlex: {not_found_count} ({not_found_count/len(df)*100:.1f}%)")
    if found_count > 0:
        print(f"✅ With Crick affiliation: {has_crick_count} ({has_crick_count/found_count*100:.1f}% of found)")
    
    print(f"\n💾 Detailed results saved to: openalex_articles_crosscheck_results.csv")
    
    return results_df

def main():
    csv_file = "Crick_Articles.csv"  # UPDATE THIS to your articles CSV filename
    
    print("\n📰 Francis Crick Institute Articles Cross-Check Tool")
    print("="*80)
    
    results = cross_check_articles(csv_file)
    
    if results is not None:
        print("\n✅ Done! Check the CSV file for detailed results.")

if __name__ == "__main__":
    main()
