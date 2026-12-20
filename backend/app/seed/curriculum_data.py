"""Beginner Python curriculum (plain data, no third-party imports).

Test case kinds:
  stdout: program reads stdin and prints; compared with expected_stdout.
  call:   learner defines `function`; it is called with `args` and compared with `expected` (JSON values).
`hidden=True` cases are never sent to learners (not even their inputs or expected values).
"""
from typing import Any


def out(stdin: str, expected: str, label: str, hidden: bool = False) -> dict[str, Any]:
    return {"kind": "stdout", "stdin": stdin, "expected_stdout": expected, "hidden": hidden, "label": label}


def call(function: str, args: list[Any], expected: Any, label: str, hidden: bool = False) -> dict[str, Any]:
    return {"kind": "call", "function": function, "args": args, "expected": expected, "hidden": hidden, "label": label}


MODULES = [
    {"sequence_number": 1, "title": "Variables and Data Types", "difficulty": 1, "description": "Store values, read input and convert between types."},
    {"sequence_number": 2, "title": "Operators", "difficulty": 1, "description": "Arithmetic, integer division, comparison and logical operators."},
    {"sequence_number": 3, "title": "Conditional Statements", "difficulty": 2, "description": "Make decisions with if, elif and else."},
    {"sequence_number": 4, "title": "For Loops", "difficulty": 2, "description": "Repeat work with for and range()."},
    {"sequence_number": 5, "title": "While Loops", "difficulty": 2, "description": "Repeat until a condition changes."},
    {"sequence_number": 6, "title": "Functions", "difficulty": 3, "description": "Define reusable functions with parameters and return values."},
    {"sequence_number": 7, "title": "Lists", "difficulty": 3, "description": "Store and process sequences of values."},
    {"sequence_number": 8, "title": "Strings", "difficulty": 3, "description": "Inspect and transform text."},
    {"sequence_number": 9, "title": "Dictionaries", "difficulty": 3, "description": "Map keys to values and count things."},
]

_C = [  # (name, module, description, prerequisites)
    ("variables", 1, "Assigning and reusing values.", []),
    ("data_types", 1, "int, float and str, and converting between them.", ["variables"]),
    ("arithmetic_operators", 2, "+, -, *, /, //, % and precedence.", ["variables"]),
    ("comparison_logic", 2, "Comparison and logical operators producing booleans.", ["arithmetic_operators"]),
    ("conditionals", 3, "if / elif / else branching.", ["comparison_logic"]),
    ("for_loops", 4, "Iterating with for and range().", ["arithmetic_operators"]),
    ("loop_accumulation", 4, "Building a result across loop iterations.", ["for_loops"]),
    ("while_loops", 5, "Condition-controlled repetition.", ["conditionals"]),
    ("functions", 6, "Defining and calling functions.", ["variables"]),
    ("return_values", 6, "Returning values rather than printing them.", ["functions"]),
    ("lists", 7, "Creating and building lists.", ["for_loops"]),
    ("list_iteration", 7, "Processing list items one by one.", ["lists"]),
    ("strings", 8, "String indexing, slicing and comparison.", ["data_types"]),
    ("string_methods", 8, "split, join, lower and friends.", ["strings"]),
    ("dictionaries", 9, "Key-value lookup.", ["lists"]),
    ("dict_counting", 9, "Counting occurrences with dictionaries.", ["dictionaries", "for_loops"]),
]
CONCEPTS = [{"name": n, "module": m, "description": d, "prerequisites": p} for n, m, d, p in _C]

EXERCISES: list[dict[str, Any]] = []
_pos: dict[int, int] = {}


def _ex(slug, module, concept, title, difficulty, description, objectives, starter, examples, hints, behavior, solution, tests, misconceptions=()):
    _pos[module] = _pos.get(module, 0) + 1
    EXERCISES.append({
        "slug": slug, "module": module, "concept": concept, "position": _pos[module], "title": title,
        "difficulty": difficulty, "description": description, "learning_objectives": objectives,
        "starter_code": starter, "examples": examples, "hints": hints, "expected_behavior": behavior,
        "reference_solution": solution, "test_cases": tests, "common_misconceptions": list(misconceptions),
    })


# ---- Module 1: Variables and Data Types
_ex("hello_name", 1, "variables", "Greet by name", 1,
    "Read a name with `input()` and print `Hello, <name>!`.",
    ["Read text with input()", "Store a value in a variable", "Build text with an f-string"],
    "name = input()\n# Print the greeting below\n",
    [{"input": "Ada", "output": "Hello, Ada!"}],
    ["input() returns what the user typed, as text.", "An f-string such as f\"Hi {x}\" inserts a variable into text."],
    "Prints exactly one line: Hello, followed by the name and an exclamation mark.",
    'name = input()\nprint(f"Hello, {name}!")\n',
    [out("Ada\n", "Hello, Ada!\n", "Name: Ada"), out("World\n", "Hello, World!\n", "Name: World"),
     out("Mary Ann\n", "Hello, Mary Ann!\n", "Name with a space", True), out("\n", "Hello, !\n", "Empty name", True)])

_ex("add_two_numbers", 1, "data_types", "Add two numbers", 1,
    "Read two integers (one per line) and print their sum.",
    ["Convert text to int with int()", "Tell text apart from numbers"],
    "a = input()\nb = input()\n# Print the sum of a and b\n",
    [{"input": "3\n4", "output": "7"}],
    ["input() always gives text; '3' + '4' joins text instead of adding numbers.", "Wrap input() in int() to get a number."],
    "Prints a single integer: the sum of the two inputs.",
    "a = int(input())\nb = int(input())\nprint(a + b)\n",
    [out("3\n4\n", "7\n", "3 + 4"), out("10\n20\n", "30\n", "10 + 20"),
     out("-5\n5\n", "0\n", "Negative number", True), out("0\n0\n", "0\n", "Zeros", True)],
    ["Concatenating strings instead of adding integers ('34')."])

# ---- Module 2: Operators
_ex("seconds_to_minutes", 2, "arithmetic_operators", "Minutes and seconds", 2,
    "Read a number of seconds and print it as `<M> minutes <S> seconds`.",
    ["Use // for whole-number division", "Use % for the remainder"],
    "total = int(input())\n# Print minutes and remaining seconds\n",
    [{"input": "125", "output": "2 minutes 5 seconds"}],
    ["How many whole minutes fit in total seconds? That is //.", "What is left over after removing whole minutes? That is %."],
    "Prints one line in the form `<M> minutes <S> seconds` (always the plural words).",
    'total = int(input())\nprint(f"{total // 60} minutes {total % 60} seconds")\n',
    [out("125\n", "2 minutes 5 seconds\n", "125 seconds"), out("60\n", "1 minutes 0 seconds\n", "Exactly one minute"),
     out("59\n", "0 minutes 59 seconds\n", "Under a minute", True), out("0\n", "0 minutes 0 seconds\n", "Zero", True),
     out("3661\n", "61 minutes 1 seconds\n", "More than an hour", True)],
    ["Using / (float division) instead of //."])

_ex("is_teenager", 2, "comparison_logic", "Teenager check", 2,
    "Read an age and print `True` if it is between 13 and 19 inclusive, otherwise `False`.",
    ["Use comparison operators", "Combine conditions", "Print a boolean value"],
    "age = int(input())\n# Print True or False\n",
    [{"input": "15", "output": "True"}, {"input": "12", "output": "False"}],
    ["A comparison such as age > 5 is itself a value (True or False).", "Both ends are included: 13 and 19 count."],
    "Prints True or False on a single line.",
    "age = int(input())\nprint(13 <= age <= 19)\n",
    [out("15\n", "True\n", "Age 15"), out("12\n", "False\n", "Age 12"),
     out("13\n", "True\n", "Lower boundary", True), out("19\n", "True\n", "Upper boundary", True),
     out("20\n", "False\n", "Just above", True)],
    ["Using > / < instead of >= / <= at the boundaries."])

# ---- Module 3: Conditionals
_ex("sign_of_number", 3, "conditionals", "Positive, negative or zero", 1,
    "Read an integer and print `positive`, `negative` or `zero`.",
    ["Write if / elif / else", "Handle the zero case"],
    "n = int(input())\n# Print positive, negative or zero\n",
    [{"input": "5", "output": "positive"}, {"input": "0", "output": "zero"}],
    ["Three outcomes need an if, an elif and an else.", "Zero is neither positive nor negative."],
    "Prints exactly one of the three words.",
    'n = int(input())\nif n > 0:\n    print("positive")\nelif n < 0:\n    print("negative")\nelse:\n    print("zero")\n',
    [out("5\n", "positive\n", "Positive"), out("-3\n", "negative\n", "Negative"),
     out("0\n", "zero\n", "Zero", True), out("1\n", "positive\n", "Smallest positive", True), out("-1\n", "negative\n", "Largest negative", True)])

_ex("letter_grade", 3, "conditionals", "Letter grade", 2,
    "Read a score (0-100) and print a grade: A for 90+, B for 80+, C for 70+, D for 60+, otherwise F.",
    ["Order conditions correctly", "Handle boundary values"],
    "score = int(input())\n# Print the letter grade\n",
    [{"input": "85", "output": "B"}],
    ["Check the highest threshold first.", "With elif, each later branch only runs if the earlier ones failed."],
    "Prints a single letter A, B, C, D or F.",
    'score = int(input())\nif score >= 90:\n    print("A")\nelif score >= 80:\n    print("B")\nelif score >= 70:\n    print("C")\nelif score >= 60:\n    print("D")\nelse:\n    print("F")\n',
    [out("95\n", "A\n", "95"), out("85\n", "B\n", "85"), out("72\n", "C\n", "72"), out("65\n", "D\n", "65"), out("30\n", "F\n", "30"),
     out("90\n", "A\n", "Boundary 90", True), out("80\n", "B\n", "Boundary 80", True), out("70\n", "C\n", "Boundary 70", True),
     out("60\n", "D\n", "Boundary 60", True), out("59\n", "F\n", "Just below D", True), out("100\n", "A\n", "Maximum", True), out("0\n", "F\n", "Minimum", True)],
    ["Using > instead of >= so boundary scores get the wrong grade."])

# ---- Module 4: For loops
_ex("multiplication_table", 4, "for_loops", "Multiplication table", 1,
    "Read n and print its multiplication table from 1 to 10, one line per row, like `3 x 1 = 3`.",
    ["Use for with range()", "Know that range(a, b) stops before b"],
    "n = int(input())\n# Print n x 1 up to n x 10\n",
    [{"input": "3", "output": "3 x 1 = 3\n3 x 2 = 6\n...\n3 x 10 = 30"}],
    ["range(1, 11) gives 1 through 10.", "Format each row with an f-string."],
    "Prints exactly 10 lines.",
    'n = int(input())\nfor i in range(1, 11):\n    print(f"{n} x {i} = {n * i}")\n',
    [out(f"{n}\n", "".join(f"{n} x {i} = {n * i}\n" for i in range(1, 11)), f"Table of {n}", h)
     for n, h in ((3, False), (7, False), (1, True), (12, True), (0, True))],
    ["range(1, 10) stops at 9 (off-by-one)."])

_ex("sum_to_n", 4, "loop_accumulation", "Sum from 1 to n", 2,
    "Read n and print the sum of all integers from 1 to n inclusive. For n = 0 print 0.",
    ["Accumulate a total across iterations", "Include the last value in range()"],
    "n = int(input())\ntotal = 0\n# Add each number from 1 to n to total\nprint(total)\n",
    [{"input": "10", "output": "55"}],
    ["After each iteration, total should contain everything added so far.", "Does your loop add to total or replace it?", "range(1, n) does not include n."],
    "Prints one integer.",
    "n = int(input())\ntotal = 0\nfor i in range(1, n + 1):\n    total += i\nprint(total)\n",
    [out("10\n", "55\n", "n = 10"), out("1\n", "1\n", "n = 1"), out("5\n", "15\n", "n = 5"),
     out("100\n", "5050\n", "Larger n", True), out("0\n", "0\n", "n = 0", True), out("3\n", "6\n", "n = 3", True)],
    ["Overwriting total (total = i) instead of accumulating.", "range(1, n) excludes n (off-by-one)."])

# ---- Module 5: While loops
_ex("countdown", 5, "while_loops", "Countdown", 2,
    "Read n and print n, n-1, ... 1 on separate lines, then `Liftoff!`.",
    ["Write a while condition", "Update the loop variable so the loop ends"],
    "n = int(input())\n# Count down with a while loop\n",
    [{"input": "3", "output": "3\n2\n1\nLiftoff!"}],
    ["The loop must change n, otherwise it never stops.", "Print Liftoff! after the loop, not inside it."],
    "Prints n lines then Liftoff!. For n = 0 prints only Liftoff!.",
    'n = int(input())\nwhile n > 0:\n    print(n)\n    n -= 1\nprint("Liftoff!")\n',
    [out("3\n", "3\n2\n1\nLiftoff!\n", "n = 3"), out("1\n", "1\nLiftoff!\n", "n = 1"),
     out("0\n", "Liftoff!\n", "n = 0", True), out("5\n", "5\n4\n3\n2\n1\nLiftoff!\n", "n = 5", True)],
    ["Forgetting to update n (infinite loop)."])

_ex("digit_sum", 5, "while_loops", "Sum of digits", 3,
    "Read a non-negative integer and print the sum of its digits.",
    ["Use % 10 and // 10 to peel off digits", "Loop until the number reaches 0"],
    "n = int(input())\n# Add up the digits of n\n",
    [{"input": "123", "output": "6"}],
    ["n % 10 is the last digit.", "n // 10 removes the last digit."],
    "Prints one integer.",
    "n = int(input())\ntotal = 0\nwhile n > 0:\n    total += n % 10\n    n //= 10\nprint(total)\n",
    [out("123\n", "6\n", "123"), out("9\n", "9\n", "Single digit"), out("0\n", "0\n", "Zero", True),
     out("1001\n", "2\n", "Zeros inside", True), out("99999\n", "45\n", "Many digits", True)])

# ---- Module 6: Functions
_ex("celsius_to_fahrenheit", 6, "functions", "Temperature conversion", 2,
    "Define `celsius_to_fahrenheit(c)` that returns the temperature in Fahrenheit (F = C * 9/5 + 32).",
    ["Define a function with a parameter", "Return a value"],
    "def celsius_to_fahrenheit(c):\n    # return the converted temperature\n    pass\n",
    [{"input": "celsius_to_fahrenheit(100)", "output": "212.0"}],
    ["The function should give the value back, not print it.", "Apply the formula to the parameter c."],
    "Returns a number; prints nothing required.",
    "def celsius_to_fahrenheit(c):\n    return c * 9 / 5 + 32\n",
    [call("celsius_to_fahrenheit", [100], 212.0, "100 C"), call("celsius_to_fahrenheit", [0], 32.0, "0 C"),
     call("celsius_to_fahrenheit", [-40], -40.0, "-40 C", True), call("celsius_to_fahrenheit", [20], 68.0, "20 C", True),
     call("celsius_to_fahrenheit", [10], 50.0, "10 C", True)],
    ["Using print instead of return (function returns None)."])

_ex("max_of_three", 6, "return_values", "Largest of three", 3,
    "Define `max_of_three(a, b, c)` that returns the largest value. Do not use the built-in `max`.",
    ["Compare several values", "Return from a function"],
    "def max_of_three(a, b, c):\n    pass\n",
    [{"input": "max_of_three(1, 5, 3)", "output": "5"}],
    ["Keep a variable holding the largest value seen so far.", "Compare it to each of the other values."],
    "Returns the largest of the three arguments.",
    "def max_of_three(a, b, c):\n    result = a\n    if b > result:\n        result = b\n    if c > result:\n        result = c\n    return result\n",
    [call("max_of_three", [1, 2, 3], 3, "Increasing"), call("max_of_three", [3, 2, 1], 3, "Decreasing"),
     call("max_of_three", [2, 3, 1], 3, "Middle largest", True), call("max_of_three", [5, 5, 5], 5, "All equal", True),
     call("max_of_three", [-1, -2, -3], -1, "Negatives", True)])

# ---- Module 7: Lists
_ex("count_positive", 7, "list_iteration", "Count positive numbers", 2,
    "Define `count_positive(numbers)` returning how many items in the list are greater than 0.",
    ["Loop over a list", "Count items that meet a condition"],
    "def count_positive(numbers):\n    pass\n",
    [{"input": "count_positive([1, -2, 3])", "output": "2"}],
    ["Start a counter at 0.", "Zero is not positive."],
    "Returns an integer; works for an empty list.",
    "def count_positive(numbers):\n    count = 0\n    for n in numbers:\n        if n > 0:\n            count += 1\n    return count\n",
    [call("count_positive", [[1, -2, 3]], 2, "Mixed"), call("count_positive", [[-1, -2]], 0, "None positive"),
     call("count_positive", [[]], 0, "Empty list", True), call("count_positive", [[0, 0]], 0, "Zeros", True),
     call("count_positive", [[5]], 1, "Single item", True)])

_ex("remove_duplicates", 7, "lists", "Remove duplicates", 3,
    "Define `remove_duplicates(items)` returning a new list with duplicates removed, keeping the first occurrence order.",
    ["Build a new list", "Check membership with `in`"],
    "def remove_duplicates(items):\n    pass\n",
    [{"input": "remove_duplicates([1, 2, 2, 3, 1])", "output": "[1, 2, 3]"}],
    ["Start with an empty result list.", "Only append an item if it is not already in result."],
    "Returns a new list; order of first appearance is preserved.",
    "def remove_duplicates(items):\n    result = []\n    for item in items:\n        if item not in result:\n            result.append(item)\n    return result\n",
    [call("remove_duplicates", [[1, 2, 2, 3, 1]], [1, 2, 3], "Numbers"), call("remove_duplicates", [["a", "a"]], ["a"], "Strings"),
     call("remove_duplicates", [[]], [], "Empty list", True), call("remove_duplicates", [[3, 1, 2]], [3, 1, 2], "No duplicates", True)],
    ["Using set() and losing the original order."])

# ---- Module 8: Strings
_ex("is_palindrome", 8, "strings", "Palindrome check", 3,
    "Define `is_palindrome(text)` returning True if the text reads the same forwards and backwards, ignoring case, spaces and punctuation.",
    ["Normalize a string", "Reverse with slicing"],
    "def is_palindrome(text):\n    pass\n",
    [{"input": "is_palindrome(\"Racecar\")", "output": "True"}],
    ["Keep only letters and digits, in lower case.", "text[::-1] reverses a string."],
    "Returns True or False.",
    'def is_palindrome(text):\n    cleaned = "".join(ch.lower() for ch in text if ch.isalnum())\n    return cleaned == cleaned[::-1]\n',
    [call("is_palindrome", ["Racecar"], True, "Racecar"), call("is_palindrome", ["hello"], False, "hello"),
     call("is_palindrome", ["A man a plan a canal Panama"], True, "Spaces"),
     call("is_palindrome", [""], True, "Empty string", True), call("is_palindrome", ["ab"], False, "Two letters", True),
     call("is_palindrome", ["Was it a car or a cat I saw?"], True, "Punctuation", True)])

_ex("reverse_words", 8, "string_methods", "Reverse word order", 3,
    "Define `reverse_words(sentence)` returning the sentence with its words in reverse order, separated by single spaces.",
    ["Use split() and join()", "Reverse a list"],
    "def reverse_words(sentence):\n    pass\n",
    [{"input": "reverse_words(\"hello big world\")", "output": "world big hello"}],
    ["split() turns a sentence into a list of words.", "\" \".join(list) glues them back together."],
    "Returns a string.",
    'def reverse_words(sentence):\n    return " ".join(sentence.split()[::-1])\n',
    [call("reverse_words", ["hello world"], "world hello", "Two words"), call("reverse_words", ["a b c"], "c b a", "Three words"),
     call("reverse_words", ["single"], "single", "One word", True), call("reverse_words", [""], "", "Empty string", True)])

# ---- Module 9: Dictionaries
_ex("lookup_price", 9, "dictionaries", "Price lookup", 1,
    "Define `lookup_price(prices, item)` returning the price of item from the dictionary, or 0 if it is missing.",
    ["Read from a dictionary", "Handle missing keys"],
    "def lookup_price(prices, item):\n    pass\n",
    [{"input": "lookup_price({\"apple\": 3}, \"apple\")", "output": "3"}],
    ["Indexing a missing key raises an error.", "dict.get(key, default) returns a default instead."],
    "Returns the stored price or 0.",
    "def lookup_price(prices, item):\n    return prices.get(item, 0)\n",
    [call("lookup_price", [{"apple": 3, "pear": 5}, "apple"], 3, "Present"), call("lookup_price", [{"apple": 3}, "kiwi"], 0, "Missing"),
     call("lookup_price", [{}, "x"], 0, "Empty dictionary", True)])

_ex("word_count", 9, "dict_counting", "Count words", 3,
    "Define `word_count(text)` returning a dictionary of how many times each word appears. Ignore case; words are separated by whitespace.",
    ["Build a dictionary while looping", "Update counts"],
    "def word_count(text):\n    pass\n",
    [{"input": "word_count(\"a b a\")", "output": "{'a': 2, 'b': 1}"}],
    ["Start with an empty dictionary.", "counts.get(word, 0) + 1 handles first-time words."],
    "Returns a dict mapping lower-cased words to integer counts.",
    "def word_count(text):\n    counts = {}\n    for word in text.lower().split():\n        counts[word] = counts.get(word, 0) + 1\n    return counts\n",
    [call("word_count", ["a b a"], {"a": 2, "b": 1}, "Simple"), call("word_count", ["Hello hello"], {"hello": 2}, "Case-insensitive"),
     call("word_count", [""], {}, "Empty text", True), call("word_count", ["one"], {"one": 1}, "One word", True)])

CURRICULUM = {"modules": MODULES, "concepts": CONCEPTS, "exercises": EXERCISES}
