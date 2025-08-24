import csv
import re
import ast
from urllib.parse import quote
import unicodedata

def sanitize_uri(text):
    """Convert text to a valid URI component by removing/replacing invalid characters."""
    # First normalize unicode characters
    text = unicodedata.normalize('NFKD', text)
    # Remove special characters and replace spaces with underscores
    sanitized = re.sub(r'[^\w\s-]', '', text)
    sanitized = re.sub(r'\s+', '_', sanitized.strip())
    return quote(sanitized.lower())

def filter_asterisk_ingredients(ingredients):
    """Filter out ingredients that start with *, **, or ***."""
    filtered_ingredients = []
    asterisk_notes = []
    
    for ingredient in ingredients:
        ingredient = ingredient.strip()
        if ingredient.startswith('***') or ingredient.startswith('**') or ingredient.startswith('*'):
            # Store asterisk notes separately in case we want to log them
            asterisk_notes.append(ingredient)
        else:
            filtered_ingredients.append(ingredient)
    
    return filtered_ingredients, asterisk_notes

def parse_ingredients_list_with_asterisk_tracking(ingredients_str):
    """Parse ingredients and return both filtered ingredients and asterisk notes."""
    try:
        # First fix encoding issues
        ingredients_str = fix_encoding_issues(ingredients_str)
        
        # Try to evaluate as Python list
        ingredients = ast.literal_eval(ingredients_str)
        
        parsed_ingredients = []
        for ingredient in ingredients:
            ingredient = fix_encoding_issues(ingredient.strip())
            if ingredient:
                parsed_ingredients.append(ingredient)
        
        # Filter out asterisk ingredients and return both lists
        return filter_asterisk_ingredients(parsed_ingredients)
        
    except (ValueError, SyntaxError):
        # If that fails, try basic string parsing
        ingredients_str = fix_encoding_issues(ingredients_str)
        if ingredients_str.startswith('[') and ingredients_str.endswith(']'):
            # Remove brackets and split by quotes
            content = ingredients_str[1:-1]
            ingredients = re.findall(r"'([^']*)'", content)
            raw_ingredients = [fix_encoding_issues(ingredient.strip()) for ingredient in ingredients if ingredient.strip()]
            
            # Filter out asterisk ingredients and return both lists
            return filter_asterisk_ingredients(raw_ingredients)
        else:
            raw_ingredient = fix_encoding_issues(ingredients_str.strip())
            if raw_ingredient:
                # Filter single ingredient too and return both lists
                return filter_asterisk_ingredients([raw_ingredient])
            return [], []

def parse_ingredients_list(ingredients_str):
    """Parse the ingredients string into individual ingredients with quantities."""
    try:
        # First fix encoding issues
        ingredients_str = fix_encoding_issues(ingredients_str)
        
        # Try to evaluate as Python list
        ingredients = ast.literal_eval(ingredients_str)
        
        parsed_ingredients = []
        for ingredient in ingredients:
            ingredient = fix_encoding_issues(ingredient.strip())
            if ingredient:
                parsed_ingredients.append(ingredient)
        
        # Filter out asterisk ingredients
        filtered_ingredients, _ = filter_asterisk_ingredients(parsed_ingredients)
        return filtered_ingredients
        
    except (ValueError, SyntaxError):
        # If that fails, try basic string parsing
        ingredients_str = fix_encoding_issues(ingredients_str)
        if ingredients_str.startswith('[') and ingredients_str.endswith(']'):
            # Remove brackets and split by quotes
            content = ingredients_str[1:-1]
            ingredients = re.findall(r"'([^']*)'", content)
            raw_ingredients = [fix_encoding_issues(ingredient.strip()) for ingredient in ingredients if ingredient.strip()]
            
            # Filter out asterisk ingredients
            filtered_ingredients, _ = filter_asterisk_ingredients(raw_ingredients)
            return filtered_ingredients
        else:
            raw_ingredient = fix_encoding_issues(ingredients_str.strip())
            if raw_ingredient:
                # Filter single ingredient too
                filtered_ingredients, _ = filter_asterisk_ingredients([raw_ingredient])
                return filtered_ingredients
            return []

def fix_encoding_issues(text):
    """Fix common encoding issues found in the data."""
    if not isinstance(text, str):
        return str(text)
    
    # Common encoding fixes based on the sample data
    encoding_fixes = {
        '¬Ω': '½',           # half fraction
        '¬æ': '½',           # another half fraction
        '¬º': '¼',           # quarter fraction
        '‚Äì': '–',          # en dash
        '‚Äô': '\'',          # right single quotation mark
        '‚Äù': '"',          # right double quotation mark
        '‚Äú': '"',          # left double quotation mark
        '‚Ä¶': '…',          # ellipsis
        '¬∞': '°',           # degree symbol
        'Å\'º': '¼',          # another quarter fraction
        'Å\'≤': '½',          # another half fraction
        'Å\'≥': '¾',          # three quarters fraction
        '‚Öì': '½',          # another half encoding
    }
    
    for bad_char, good_char in encoding_fixes.items():
        text = text.replace(bad_char, good_char)
    
    return text

def clean_text(text):
    """Clean text for RDF literal values."""
    if not isinstance(text, str):
        return str(text)
    
    # First fix encoding issues
    text = fix_encoding_issues(text)
    
    # Replace problematic characters for RDF
    text = text.replace('"', '\\"')
    text = text.replace('\n', '\\n')
    text = text.replace('\r', '\\r')
    text = text.replace('\t', ' ')
    
    return text

def extract_ingredient_info(ingredient_text):
    """Extract ingredient name from full ingredient text (removing quantities)."""
    # Remove quantities and common measurement words
    measurements = [
        r'\d+\s*(?:cups?|tbsps?|tsps?|tablespoons?|teaspoons?|ounces?|oz\.?|pounds?|lbs?\.?|grams?|g\.?)',
        r'\d+\s*(?:inches?|in\.?|")',
        r'\d+[\s\-]*(?:lb\.?|pound)',
        r'½|¼|¾|⅓|⅔|⅛|⅜|⅝|⅞',
        r'\d+/\d+',
        r'\d+',
        r'about\s+\d+',
        r'approximately\s+\d+',
        r'such as [^,)]+',
        r'\([^)]*\)',
        r',\s*[^,]*(?:chopped|diced|sliced|minced|grated|cut)',
    ]
    
    clean_ingredient = ingredient_text.strip()
    
    # Remove measurements
    for pattern in measurements:
        clean_ingredient = re.sub(pattern, '', clean_ingredient, flags=re.IGNORECASE)
    
    # Remove leading/trailing punctuation and whitespace
    clean_ingredient = re.sub(r'^[,\s\-]+|[,\s\-]+$', '', clean_ingredient)
    
    # Take first major ingredient if comma-separated
    if ',' in clean_ingredient:
        clean_ingredient = clean_ingredient.split(',')[0].strip()
    
    return clean_ingredient.strip()

def determine_cuisine(title, instructions):
    """Determine cuisine type based on recipe title and instructions."""
    text = (title + ' ' + instructions).lower()
    
    cuisine_keywords = {
        'italian': ['italian', 'pasta', 'parmigiano', 'parmesan', 'mozzarella', 'basil', 'oregano', 'marinara'],
        'american': ['mac and cheese', 'thanksgiving', 'barbecue', 'bbq', 'american'],
        'mediterranean': ['olive oil', 'mediterranean', 'feta', 'olives', 'za\'atar'],
        'asian': ['soy sauce', 'ginger', 'sesame', 'rice', 'miso', 'asian'],
        'mexican': ['cumin', 'chili', 'salsa', 'mexican', 'tortilla'],
        'french': ['french', 'beurre', 'cream', 'wine', 'herbs de provence']
    }
    
    for cuisine, keywords in cuisine_keywords.items():
        if any(keyword in text for keyword in keywords):
            return cuisine
    
    return 'american'  # default

def determine_cooking_methods(instructions):
    """Determine cooking methods from instructions."""
    instructions_lower = instructions.lower()
    methods = []
    
    method_keywords = {
        'bake': ['bake', 'baking', 'oven', 'roast', 'roasting'],
        'saute': ['sauté', 'saute', 'pan', 'skillet'],
        'boil': ['boil', 'boiling'],
        'simmer': ['simmer', 'simmering'],
        'pan_fry': ['fry', 'frying', 'pan-fry'],
        'grill': ['grill', 'grilling'],
        'steam': ['steam', 'steaming']
    }
    
    for method, keywords in method_keywords.items():
        if any(keyword in instructions_lower for keyword in keywords):
            methods.append(method)
    
    return methods if methods else ['bake']  # default method

def determine_dietary_restrictions(ingredients, title):
    """Determine dietary restrictions based on ingredients."""
    restrictions = []
    
    # Convert ingredients to lowercase for checking
    all_ingredients = ' '.join(ingredients).lower() + ' ' + title.lower()
    
    # Check for vegetarian (no meat/fish)
    meat_keywords = ['chicken', 'beef', 'pork', 'lamb', 'turkey', 'fish', 'salmon', 'tuna', 'sausage', 'bacon', 'ham']
    if not any(meat in all_ingredients for meat in meat_keywords):
        restrictions.append('vegetarian')
    
    # Check for gluten-free (no wheat/flour products)
    gluten_keywords = ['flour', 'bread', 'pasta', 'wheat', 'barley', 'rye']
    if not any(gluten in all_ingredients for gluten in gluten_keywords):
        restrictions.append('gluten_free')
    
    # Check for low-carb (no pasta, bread, potatoes, rice)
    carb_keywords = ['pasta', 'bread', 'potato', 'rice', 'macaroni', 'noodle']
    if not any(carb in all_ingredients for carb in carb_keywords):
        restrictions.append('low_carb')
    
    return restrictions

def estimate_time_and_servings(instructions):
    """Estimate cooking/prep time and servings from instructions."""
    # Look for time mentions
    time_patterns = [
        r'(\d+)\s*(?:to\s*)?(\d+)?\s*minutes?',
        r'(\d+)\s*(?:to\s*)?(\d+)?\s*hours?',
        r'about\s*(\d+)\s*minutes?'
    ]
    
    times = []
    for pattern in time_patterns:
        matches = re.findall(pattern, instructions, re.IGNORECASE)
        for match in matches:
            if isinstance(match, tuple):
                times.extend([int(x) for x in match if x.isdigit()])
            else:
                times.append(int(match))
    
    # Estimate times
    prep_time = 15  # default
    cook_time = 30  # default
    
    if times:
        # Use the longest time as cook time, shorter as prep
        times.sort()
        if len(times) >= 2:
            prep_time = min(times[0], 30)
            cook_time = max(times[-1], 15)
        else:
            cook_time = times[0]
    
    # Look for serving size
    serving_patterns = [
        r'serves?\s*(\d+)',
        r'(\d+)\s*servings?',
        r'for\s*(\d+)\s*people'
    ]
    
    serves = 4  # default
    for pattern in serving_patterns:
        match = re.search(pattern, instructions, re.IGNORECASE)
        if match:
            serves = int(match.group(1))
            break
    
    return prep_time, cook_time, serves

def csv_to_turtle(csv_file_path, ttl_file_path, log_asterisk_notes=False):
    """Convert recipe CSV to Turtle RDF format matching the sample structure.
    
    Args:
        csv_file_path: Path to input CSV file
        ttl_file_path: Path to output TTL file  
        log_asterisk_notes: If True, logs ingredients that start with asterisks to a separate file
    """
    
    # TTL prefixes and header matching the sample
    ttl_content = """# Recipe Knowledge Graph - Generated from CSV
# Generated Turtle format

@prefix recipe: <http://example.org/recipes/> .
@prefix ingredient: <http://example.org/ingredients/> .
@prefix method: <http://example.org/methods/> .
@prefix cuisine: <http://example.org/cuisines/> .
@prefix diet: <http://example.org/dietary/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .

# Define classes
recipe:Recipe a rdfs:Class ;
    rdfs:label "Recipe" .

recipe:Ingredient a rdfs:Class ;
    rdfs:label "Ingredient" .

recipe:CookingMethod a rdfs:Class ;
    rdfs:label "Cooking Method" .

recipe:Cuisine a rdfs:Class ;
    rdfs:label "Cuisine" .

recipe:DietaryRestriction a rdfs:Class ;
    rdfs:label "Dietary Restriction" .

# Define properties
recipe:hasIngredient a rdf:Property ;
    rdfs:label "has ingredient" .

recipe:quantity a rdf:Property ;
    rdfs:label "quantity" .

recipe:cookingTime a rdf:Property ;
    rdfs:label "cooking time in minutes" .

recipe:prepTime a rdf:Property ;
    rdfs:label "prep time in minutes" .

recipe:serves a rdf:Property ;
    rdfs:label "serves" .

recipe:difficulty a rdf:Property ;
    rdfs:label "difficulty" .

recipe:usesMethod a rdf:Property ;
    rdfs:label "uses cooking method" .

recipe:belongsToCuisine a rdf:Property ;
    rdfs:label "belongs to cuisine" .

recipe:suitableFor a rdf:Property ;
    rdfs:label "suitable for dietary restriction" .

recipe:calories a rdf:Property ;
    rdfs:label "calories per serving" .

recipe:instructions a rdf:Property ;
    rdfs:label "cooking instructions" .

"""

    print("Starting conversion...")
    
    # Count total rows for progress tracking
    print("Counting rows...")
    total_rows = 0
    with open(csv_file_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for _ in reader:
            total_rows += 1
    
    print(f"Found {total_rows:,} recipes to process")
    
    # Track unique ingredients, methods, cuisines, and dietary restrictions
    unique_ingredients = set()
    unique_methods = set()
    unique_cuisines = set()
    unique_dietary = set()
    
    # Track asterisk notes if logging is enabled
    all_asterisk_notes = [] if log_asterisk_notes else None
    
    # First pass: collect all unique entities
    print("Analyzing recipe data...")
    with open(csv_file_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        
        for row in reader:
            title = row.get('Title', '').strip()
            if not title:
                continue
            
            instructions = row.get('Instructions', '').strip()
            ingredients_str = row.get('Ingredients', '').strip()
            
            if ingredients_str:
                # Parse ingredients and optionally capture asterisk notes
                if log_asterisk_notes:
                    raw_ingredients = parse_ingredients_list_with_asterisk_tracking(ingredients_str)
                    ingredients, asterisk_notes = raw_ingredients
                    if asterisk_notes:
                        all_asterisk_notes.extend([(title, note) for note in asterisk_notes])
                else:
                    ingredients = parse_ingredients_list(ingredients_str)
                
                for ingredient in ingredients:
                    clean_ingredient = extract_ingredient_info(ingredient)
                    if clean_ingredient:
                        unique_ingredients.add(clean_ingredient)
            
            cuisine = determine_cuisine(title, instructions)
            unique_cuisines.add(cuisine)
            
            methods = determine_cooking_methods(instructions)
            unique_methods.update(methods)
            
            dietary = determine_dietary_restrictions(ingredients if ingredients_str else [], title)
            unique_dietary.update(dietary)
    
    # Add ingredient definitions
    ttl_content += "# Ingredients\n"
    for ingredient_name in sorted(unique_ingredients):
        ingredient_uri = f"ingredient:{sanitize_uri(ingredient_name)}"
        ttl_content += f"{ingredient_uri} a recipe:Ingredient ;\n"
        ttl_content += f'    rdfs:label "{clean_text(ingredient_name)}" .\n\n'
    
    # Add cooking method definitions
    ttl_content += "# Cooking Methods\n"
    for method in sorted(unique_methods):
        method_uri = f"method:{method}"
        method_label = method.replace('_', ' ').title()
        ttl_content += f"{method_uri} a recipe:CookingMethod ;\n"
        ttl_content += f'    rdfs:label "{method_label}" .\n\n'
    
    # Add cuisine definitions
    ttl_content += "# Cuisines\n"
    for cuisine in sorted(unique_cuisines):
        cuisine_uri = f"cuisine:{cuisine}"
        cuisine_label = cuisine.title()
        ttl_content += f"{cuisine_uri} a recipe:Cuisine ;\n"
        ttl_content += f'    rdfs:label "{cuisine_label}" .\n\n'
    
    # Add dietary restriction definitions
    ttl_content += "# Dietary Restrictions\n"
    for dietary in sorted(unique_dietary):
        dietary_uri = f"diet:{dietary}"
        dietary_label = dietary.replace('_', ' ').title()
        ttl_content += f"{dietary_uri} a recipe:DietaryRestriction ;\n"
        ttl_content += f'    rdfs:label "{dietary_label}" .\n\n'
    
    # Process recipes
    ttl_content += "# Recipes\n"
    processed_count = 0
    skipped_count = 0
    
    with open(csv_file_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        
        for i, row in enumerate(reader, 1):
            title = row.get('Title', '').strip()
            if not title:
                skipped_count += 1
                continue
            
            instructions = row.get('Instructions', '').strip()
            ingredients_str = row.get('Ingredients', '').strip()
            
            # Create URI for the recipe
            recipe_uri = f"recipe:{sanitize_uri(title)}"
            
            # Start recipe definition
            ttl_content += f"{recipe_uri} a recipe:Recipe ;\n"
            ttl_content += f'    rdfs:label "{clean_text(title)}" ;\n'
            
            # Add ingredients
            if ingredients_str:
                ingredients = parse_ingredients_list(ingredients_str)
                for ingredient in ingredients:
                    clean_ingredient = extract_ingredient_info(ingredient)
                    if clean_ingredient:
                        ttl_content += "    recipe:hasIngredient [\n"
                        ttl_content += f"        recipe:ingredient ingredient:{sanitize_uri(clean_ingredient)} ;\n"
                        ttl_content += f'        recipe:quantity "{clean_text(ingredient)}"\n'
                        ttl_content += "    ] ;\n"
            
            # Add instructions
            if instructions:
                ttl_content += f'    recipe:instructions "{clean_text(instructions)}" ;\n'
            
            # Estimate times and servings
            prep_time, cook_time, serves = estimate_time_and_servings(instructions)
            ttl_content += f"    recipe:prepTime {prep_time} ;\n"
            ttl_content += f"    recipe:cookingTime {cook_time} ;\n"
            ttl_content += f"    recipe:serves {serves} ;\n"
            
            # Estimate difficulty
            difficulty = "Easy" if cook_time <= 30 else "Medium" if cook_time <= 60 else "Hard"
            ttl_content += f'    recipe:difficulty "{difficulty}" ;\n'
            
            # Estimate calories (rough estimate)
            calories = 300 + (serves * 50) + (cook_time * 5)
            ttl_content += f"    recipe:calories {calories} ;\n"
            
            # Add cooking methods
            methods = determine_cooking_methods(instructions)
            for method in methods:
                ttl_content += f"    recipe:usesMethod method:{method} ;\n"
            
            # Add cuisine
            cuisine = determine_cuisine(title, instructions)
            ttl_content += f"    recipe:belongsToCuisine cuisine:{cuisine}"
            
            # Add dietary restrictions
            dietary = determine_dietary_restrictions(ingredients if ingredients_str else [], title)
            for diet_restriction in dietary:
                ttl_content += f" ;\n    recipe:suitableFor diet:{diet_restriction}"
            
            ttl_content += " .\n\n"
            
            processed_count += 1
            
            # Show progress every 100 recipes
            if i % 100 == 0:
                percentage = (i / total_rows) * 100
                print(f"Progress: {i:,}/{total_rows:,} recipes ({percentage:.1f}%) - "
                      f"Processed: {processed_count:,}, Skipped: {skipped_count:,}")
    
    # Write to TTL file
    print("Writing TTL file...")
    with open(ttl_file_path, 'w', encoding='utf-8') as ttlfile:
        ttlfile.write(ttl_content)
    
    print("\nConversion completed!")
    print(f"Successfully processed: {processed_count:,} recipes")
    print(f"Skipped (no title): {skipped_count:,} recipes")
    print(f"Unique ingredients found: {len(unique_ingredients):,}")
    print(f"Unique cooking methods: {len(unique_methods):,}")
    print(f"Unique cuisines: {len(unique_cuisines):,}")
    print(f"Unique dietary restrictions: {len(unique_dietary):,}")
    print(f"Output file: {ttl_file_path}")
    
    # Show file size
    import os
    file_size = os.path.getsize(ttl_file_path)
    if file_size > 1024 * 1024:
        print(f"File size: {file_size / (1024 * 1024):.1f} MB")
    else:
        print(f"File size: {file_size / 1024:.1f} KB")
    
    # Write asterisk notes log if enabled
    if log_asterisk_notes and all_asterisk_notes:
        asterisk_log_file = ttl_file_path.replace('.ttl', '_asterisk_notes.txt')
        with open(asterisk_log_file, 'w', encoding='utf-8') as log_file:
            log_file.write("Ingredients starting with asterisks (filtered out during conversion):\n")
            log_file.write("=" * 70 + "\n\n")
            for recipe_title, note in all_asterisk_notes:
                log_file.write(f"Recipe: {recipe_title}\n")
                log_file.write(f"Note: {note}\n")
                log_file.write("-" * 50 + "\n")
        print(f"Asterisk notes logged to: {asterisk_log_file}")
        print(f"Total asterisk notes filtered: {len(all_asterisk_notes)}")

def main():
    """Main function to run the CSV to TTL converter."""
    import sys
    import os
    
    # Get file paths from command line arguments
    if len(sys.argv) < 2:
        print("Usage: python3 csv_to_ttl_converter.py <input_csv_file> [output_ttl_file]")
        print("Example: python3 csv_to_ttl_converter.py ./recipes.csv ./recipes.ttl")
        print("Example: python3 csv_to_ttl_converter.py ./recipes.csv")
        print("If no output file is specified, it will use the input filename with .ttl extension")
        return
    
    csv_file = sys.argv[1]
    
    # Generate output filename if not provided
    if len(sys.argv) >= 3:
        ttl_file = sys.argv[2]
    else:
        # Use input filename but change extension to .ttl
        base_name = os.path.splitext(csv_file)[0]
        ttl_file = f"{base_name}.ttl"
    
    print("Enhanced CSV to Turtle (TTL) Recipe Converter")
    print("="*50)
    print(f"Input CSV file: {csv_file}")
    print(f"Output TTL file: {ttl_file}")
    
    # Check if input file exists
    if not os.path.exists(csv_file):
        print(f"Error: Input file '{csv_file}' not found.")
        print("Please check the file path and try again.")
        return
    
    try:
        csv_to_turtle(csv_file, ttl_file)
        print("Conversion completed successfully!")
        
        # Display first few lines of the generated TTL file
        print(f"\nFirst few lines of generated TTL file ({ttl_file}):")
        print("-" * 50)
        with open(ttl_file, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f):
                if i >= 20:  # Show first 20 lines
                    print("...")
                    break
                print(line.rstrip())
                
    except FileNotFoundError:
        print(f"Error: Could not find the CSV file '{csv_file}'")
        print("Please make sure the file exists and the path is correct.")
    except Exception as e:
        print(f"Error during conversion: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()