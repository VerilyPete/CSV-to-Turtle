import csv
import re
from collections import defaultdict, Counter
import json

def is_likely_encoding_issue(text):
    """
    Detect potential encoding issues by looking for suspicious character patterns.
    """
    # Common patterns that suggest encoding issues
    suspicious_patterns = [
        r'[¬∞¬æ¬Ω¬º‚Äì‚Äô‚Äù‚Äú‚Äė‚Ä¢‚Ä°‚Ä¶‚Ä¨]',  # Sample patterns from your data
        r'Œ[ºæΩ≤≥¼½¾]',  # OE ligature followed by fraction-like chars
        r'â[€™""„‡‰Š‹ŒŽ''""•–—˜™š›œžŸ]',  # â followed by various chars
        r'Ã[€À-ÿ]',  # A with tilde followed by extended ASCII (fixed range)
        r'√[∂∆π∑∏∫ªº]',  # Square root with math symbols
        r'[ƒ∆«»¿¡¢£¤¥¦§¨©ª«¬®¯°±²³´µ¶·¸¹º»¼½¾¿]',  # Extended ASCII range
    ]
    
    try:
        for pattern in suspicious_patterns:
            if re.search(pattern, text):
                return True
    except re.error:
        # If there's still a regex error, skip pattern matching and just check character codes
        pass
    
    # Check for non-printable characters (except common whitespace)
    for char in text:
        if ord(char) > 127 and char not in ['\n', '\r', '\t']:
            # This might be an encoding issue
            return True
    
    return False

def extract_suspicious_sequences(text, context_length=10):
    """
    Extract suspicious character sequences with context.
    """
    issues = []
    
    # Find all non-ASCII characters and their context
    for i, char in enumerate(text):
        if ord(char) > 127:
            start = max(0, i - context_length)
            end = min(len(text), i + context_length + 1)
            context = text[start:end]
            
            # Mark the problematic character
            relative_pos = i - start
            marked_context = (
                context[:relative_pos] + 
                f"[{char}]" + 
                context[relative_pos + 1:]
            )
            
            issues.append({
                'char': char,
                'char_code': ord(char),
                'context': marked_context.strip(),
                'position': i
            })
    
    return issues

def scan_csv_for_encoding_issues(csv_file_path, sample_size=None):
    """
    Scan CSV file for encoding issues and create a comprehensive catalog.
    """
    print(f"Scanning {csv_file_path} for encoding issues...")
    
    # Dictionaries to store our findings
    char_frequency = Counter()
    context_examples = defaultdict(list)
    column_issues = defaultdict(lambda: defaultdict(int))
    total_rows = 0
    problematic_rows = 0
    
    try:
        with open(csv_file_path, 'r', encoding='utf-8', errors='replace') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, row in enumerate(reader, 1):
                total_rows = row_num
                row_has_issues = False
                
                # Check each column
                for column_name, value in row.items():
                    if not value:
                        continue
                        
                    value_str = str(value)
                    
                    if is_likely_encoding_issue(value_str):
                        row_has_issues = True
                        column_issues[column_name]['total_issues'] += 1
                        
                        # Extract suspicious sequences
                        issues = extract_suspicious_sequences(value_str)
                        
                        for issue in issues:
                            char = issue['char']
                            char_frequency[char] += 1
                            
                            # Store examples (limit to avoid memory issues)
                            if len(context_examples[char]) < 10:
                                context_examples[char].append({
                                    'context': issue['context'],
                                    'row': row_num,
                                    'column': column_name,
                                    'char_code': issue['char_code']
                                })
                
                if row_has_issues:
                    problematic_rows += 1
                
                # Progress indicator for large files
                if row_num % 1000 == 0:
                    print(f"Processed {row_num} rows...")
                
                # Limit processing if sample_size is specified
                if sample_size and row_num >= sample_size:
                    print(f"Stopping at sample size: {sample_size} rows")
                    break
    
    except Exception as e:
        print(f"Error reading CSV file: {e}")
        return None
    
    # Compile results
    results = {
        'summary': {
            'total_rows_scanned': total_rows,
            'problematic_rows': problematic_rows,
            'problem_percentage': round((problematic_rows / total_rows) * 100, 2) if total_rows > 0 else 0,
            'unique_problematic_chars': len(char_frequency)
        },
        'character_frequency': dict(char_frequency.most_common()),
        'character_examples': dict(context_examples),
        'column_breakdown': dict(column_issues)
    }
    
    return results

def generate_encoding_fixes(results):
    """
    Generate a comprehensive encoding fix dictionary based on scan results.
    """
    print("\nGenerating encoding fix suggestions...")
    
    # Common encoding issue patterns and their likely fixes
    common_fixes = {
        # Fractions
        '¬æ': '½',
        '¬Ω': '½', 
        '¬º': '¼',
        'Œº': '¼',
        'Œ≤': '½',
        'Œ≥': '¾',
        '‚Öì': '½',
        
        # Punctuation
        '¬∞': '°',  # degree
        '‚Äì': '–',  # en dash
        '‚Äô': ''',  # right single quote
        '‚Äù': '"',  # right double quote
        '‚Äú': '"',  # left double quote
        '‚Äė': '…',  # ellipsis
        '‚Ä¢': '™',  # trademark
        '‚Ä°': '°',  # degree
        
        # Common UTF-8 encoding issues
        'â€™': ''',
        'â€œ': '"',
        'â€': '"',
        'â€"': '–',
        'â€"': '—',  # noqa: F601
        'â€¦': '…',
    }
    
    # Start with known fixes
    suggested_fixes = common_fixes.copy()
    
    # Add any new characters found in the scan
    char_frequency = results.get('character_frequency', {})
    
    for char, frequency in char_frequency.items():
        if char not in suggested_fixes:
            # Try to guess the fix based on context or char code
            char_code = ord(char)
            
            # Add as unknown for manual review
            suggested_fixes[char] = f"[UNKNOWN_{char_code}]"
    
    return suggested_fixes

def save_results(results, output_file='encoding_issues_report.json'):
    """Save results to a JSON file for review."""
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Results saved to {output_file}")

def print_summary_report(results):
    """Print a human-readable summary of the findings."""
    print("\n" + "="*60)
    print("ENCODING ISSUES SCAN REPORT")
    print("="*60)
    
    summary = results['summary']
    print(f"Total rows scanned: {summary['total_rows_scanned']:,}")
    print(f"Rows with issues: {summary['problematic_rows']:,}")
    print(f"Problem rate: {summary['problem_percentage']}%")
    print(f"Unique problematic characters: {summary['unique_problematic_chars']}")
    
    print("\n" + "-"*40)
    print("MOST FREQUENT PROBLEMATIC CHARACTERS:")
    print("-"*40)
    
    char_freq = results['character_frequency']
    for i, (char, count) in enumerate(list(char_freq.items())[:20]):  # Top 20
        char_code = ord(char)
        print(f"{i+1:2}. '{char}' (U+{char_code:04X}) - {count:,} occurrences")
    
    print("\n" + "-"*40)
    print("SAMPLE CONTEXTS:")
    print("-"*40)
    
    examples = results['character_examples']
    for char, example_list in list(examples.items())[:10]:  # Show examples for top 10 chars
        if example_list:
            print(f"\nCharacter '{char}' (U+{ord(char):04X}):")
            for example in example_list[:3]:  # Show up to 3 examples
                print(f"  Row {example['row']}, {example['column']}: {example['context']}")
    
    print("\n" + "-"*40)
    print("ISSUES BY COLUMN:")
    print("-"*40)
    
    column_issues = results['column_breakdown']
    for column, issues in column_issues.items():
        total = issues.get('total_issues', 0)
        if total > 0:
            print(f"{column}: {total:,} issues")

def main():
    """Main function to run the encoding scanner."""
    import sys
    
    # Get CSV file path from command line argument
    if len(sys.argv) < 2:
        print("Usage: python3 encoding_scanner.py <csv_file_path> [sample_size]")
        print("Example: python3 encoding_scanner.py ./13k-recipes.csv")
        print("Example: python3 encoding_scanner.py ./13k-recipes.csv 1000")
        return
    
    csv_file = sys.argv[1]
    
    # Optional sample size from command line
    sample_size = None
    if len(sys.argv) >= 3:
        try:
            sample_size = int(sys.argv[2])
            print(f"Using sample size: {sample_size}")
        except ValueError:
            print("Warning: Invalid sample size provided, scanning entire file")
    
    print("CSV Encoding Issues Scanner")
    print("="*40)
    print(f"Scanning file: {csv_file}")
    
    # Check if file exists
    import os
    if not os.path.exists(csv_file):
        print(f"Error: File '{csv_file}' not found.")
        print("Please check the file path and try again.")
        return
    
    # Scan the CSV
    results = scan_csv_for_encoding_issues(csv_file, sample_size)
    
    if results is None:
        print("Failed to scan CSV file. Please check the file path and permissions.")
        return
    
    # Print summary report
    print_summary_report(results)
    
    # Generate encoding fixes
    suggested_fixes = generate_encoding_fixes(results)
    
    print("\n" + "-"*40)
    print("SUGGESTED ENCODING FIXES:")
    print("-"*40)
    for bad_char, good_char in list(suggested_fixes.items())[:20]:
        if len(bad_char) == 1:
            char_code = ord(bad_char)
            print(f"'{bad_char}' (U+{char_code:04X}) → '{good_char}'")
        else:
            # For multi-character sequences, show the Unicode codes of each character
            char_codes = [f"U+{ord(c):04X}" for c in bad_char]
            print(f"'{bad_char}' ({' '.join(char_codes)}) → '{good_char}'")
    
    # Save detailed results
    results['suggested_fixes'] = suggested_fixes
    save_results(results)
    
    print("\nScan complete! Check 'encoding_issues_report.json' for detailed results.")
    print("Use the suggested fixes to update the main converter script.")

if __name__ == "__main__":
    main()
