import sys
import os
from pathlib import Path
import random
import json
import textwrap
from datetime import datetime
from colorama import init, Fore, Style
from inputimeout import inputimeout, TimeoutOccurred
import asciichartpy
import logging
from dataclasses import dataclass
from typing import List, Optional, Dict, Union

# Configure logging for debugging and error tracking
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("flashquiz.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration management
@dataclass
class Config:
    FLASHCARD_FOLDER: str = "json"
    SCORE_FOLDER: str = "data"
    INPUT_TIMEOUT: int = 60
    JSON_CACHE: dict = None

    def __post_init__(self):
        self.JSON_CACHE = self.JSON_CACHE or {}

CONFIG = Config()

# Structured score data model
@dataclass
class ScoreEntry:
    timestamp: str
    correct: int
    incorrect: int
    mode: str

def clear_screen():
    """Clears the terminal screen for a clean display."""
    os.system('cls' if os.name == 'nt' else 'clear')

def indent_text(text, indent_spaces=4, width=100, color=None):
    """
    Formats text by indenting, wrapping, and optionally coloring it for better terminal display.
    Adds a blank line above each printed line.

    Args:
        text (str): The text to format.
        indent_spaces (int): Number of spaces to indent each line (default: 4).
        width (int): Maximum line width for wrapping.
        color (str): Colorama color (e.g., Fore.GREEN) for text coloring.

    Returns:
        str: Formatted text with blank line above, indentation, wrapping, and optional color.
    """
    wrapper = textwrap.TextWrapper(
        width=width,
        initial_indent=' ' * indent_spaces,
        subsequent_indent=' ' * indent_spaces
    )
    text = wrapper.fill(str(text))
    if color:
        return f"\n{color}{text}{Style.RESET_ALL}"
    return f"\n{text}"

def get_user_input(prompt, valid_inputs=None, timeout=CONFIG.INPUT_TIMEOUT, color=Fore.GREEN):
    """
    Handles user input with timeout and optional validation.

    Args:
        prompt (str): Input prompt text.
        valid_inputs (list): Optional list of valid inputs for validation.
        timeout (int): Timeout in seconds.
        color (str): Colorama color for the prompt.

    Returns:
        str: Valid user input or None if timed out/invalid.
    """
    try:
        user_input = inputimeout(prompt=indent_text(prompt, color=color), timeout=timeout).strip().lower()
        print()
        if valid_inputs and user_input not in valid_inputs:
            print(indent_text(f"Invalid input. Please enter one of {valid_inputs}.", color=Fore.RED))
            print()
            return None
        logger.debug(f"Received user input: {user_input}")
        return user_input
    except TimeoutOccurred:
        print(indent_text("Input timed out.", color=Fore.RED))
        print()
        logger.warning("Input timed out")
        return None

def load_score_data(score_file_path: Path) -> dict:
    """
    Loads score data from a JSON file into a structured format.

    Args:
        score_file_path (Path): Path to the score file.

    Returns:
        dict: Dictionary mapping categories to lists of ScoreEntry.
    """
    if not score_file_path.exists():
        logger.info(f"No score file found at {score_file_path}")
        return {}
    try:
        with score_file_path.open("r", encoding="utf-8") as f:
            raw_data = json.load(f)
        score_data = {}
        for category, entries in raw_data.items():
            if isinstance(entries, dict):
                entries = [{
                    "timestamp": "legacy",
                    "correct": entries.get("correct", 0),
                    "incorrect": entries.get("incorrect", 0),
                    "mode": "flashcard"
                }]
            score_data[category] = [ScoreEntry(**entry) for entry in entries]
        logger.info(f"Loaded score data from {score_file_path}")
        return score_data
    except Exception as e:
        logger.error(f"Error loading score data from {score_file_path}: {e}")
        return {}

def save_score_data(score_data: dict, score_file_path: Path) -> None:
    """
    Saves score data to a JSON file.

    Args:
        score_data (dict): Dictionary of category to ScoreEntry lists.
        score_file_path (Path): Path to the score file.
    """
    score_file_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        serializable_data = {
            category: [entry.__dict__ for entry in entries]
            for category, entries in score_data.items()
        }
        with score_file_path.open("w", encoding="utf-8") as f:
            json.dump(serializable_data, f, indent=4)
        logger.info(f"Saved score data to {score_file_path}")
    except Exception as e:
        logger.error(f"Error saving score data to {score_file_path}: {e}")
        print(indent_text(f"Error saving score data: {e}", color=Fore.RED))
        print()

def plot_performance_history(score_data: dict, category: str) -> str:
    """
    Generates an ASCII chart visualizing performance history for a specific category.

    Args:
        score_data (dict): Loaded score data containing performance history.
        category (str): Category for which to plot performance.

    Returns:
        str: ASCII chart or message if insufficient data.
    """
    if category not in score_data or not score_data[category] or len(score_data[category]) < 2:
        logger.info(f"Insufficient data to plot performance for category '{category}'")
        return indent_text(f"No sufficient data to plot performance for '{category}'.", color=Fore.YELLOW)
    
    correct = [entry.correct for entry in score_data[category]]
    incorrect = [entry.incorrect for entry in score_data[category]]
    labels = [f"{entry.timestamp[-5:]} ({entry.mode[0].upper()})" for entry in score_data[category]]
    config = {
        "height": 10,
        "colors": [asciichartpy.green, asciichartpy.red]
    }
    chart = asciichartpy.plot([correct, incorrect], config)
    return f"{indent_text(f'{category} Performance (✔ Correct, ✘ Incorrect):', color=Fore.CYAN)}\n{chart}"

def show_performance_history(score_file_path: Path) -> None:
    """
    Displays performance history for all categories with ASCII charts.

    Args:
        score_file_path (Path): Path to the score file.
    """
    score_data = load_score_data(score_file_path)

    if not score_data:
        print(indent_text("No performance history found. Play some categories first!", color=Fore.YELLOW))
        print()
        return

    print(indent_text("📈 Performance History", color=Fore.CYAN))
    print()
    print(indent_text("-" * 50, color=Fore.BLUE))
    print()

    for category in sorted(score_data):
        print(indent_text(f"{category}:", color=Fore.MAGENTA))
        print()
        for entry in score_data[category]:
            timestamp = entry.timestamp
            correct = entry.correct
            incorrect = entry.incorrect
            mode = entry.mode
            total = correct + incorrect
            percent = (correct / total * 100) if total else 0
            print(indent_text(f"  [{timestamp}] Mode: {mode.capitalize()} | ✔ {correct} | ✘ {incorrect}   ({percent:.1f}% correct)", color=Fore.WHITE))
            print()
        print(plot_performance_history(score_data, category))
        print()

def create_sample_flashcard_file() -> Optional[Path]:
    """
    Creates a sample flashcard JSON file with example questions for first-time users.

    Returns:
        Path: Path to the created sample file, or None if creation fails.
    """
    sample_file = Path(CONFIG.FLASHCARD_FOLDER) / "sample.json"
    sample_data = {
        "General Knowledge": {
            "What is the capital of France?": "Paris",
            "What is 2 + 2?": "4"
        }
    }
    try:
        sample_file.parent.mkdir(parents=True, exist_ok=True)
        with sample_file.open("w", encoding="utf-8") as f:
            json.dump(sample_data, f, indent=4)
        logger.info(f"Created sample flashcard file at {sample_file}")
        return sample_file
    except Exception as e:
        logger.error(f"Error creating sample flashcard file: {e}")
        print(indent_text(f"Error creating sample flashcard file: {e}", color=Fore.RED))
        print()
        return None

def choose_flashcards_file() -> Optional[Path]:
    """
    Prompts the user to select a flashcard JSON file or create a sample one if none exist.

    Returns:
        Path: Path to the selected flashcard file, or None if selection fails or user exits.
    """
    clear_screen()
    Path(CONFIG.FLASHCARD_FOLDER).mkdir(parents=True, exist_ok=True)
    json_files = [f for f in Path(CONFIG.FLASHCARD_FOLDER).glob("*.json")]

    if not json_files:
        print(indent_text(f"No JSON flashcard files found in the '{CONFIG.FLASHCARD_FOLDER}' directory.", color=Fore.YELLOW))
        print(indent_text("Would you like to create a sample flashcard file? (y/n): ", color=Fore.GREEN))
        choice = get_user_input("", valid_inputs=['y', 'n'])
        if choice == 'y':
            sample_file = create_sample_flashcard_file()
            if sample_file:
                json_files = [sample_file]
            else:
                return None
        else:
            return None

    print(indent_text("Select a flashcard file to load:", color=Fore.CYAN))
    print()
    for i, file in enumerate(json_files):
        print(indent_text(f"{i + 1}. {file.name}", color=Fore.WHITE))
        print()
    print(indent_text("0. Exit", color=Fore.WHITE))
    print()

    choice = get_user_input("Enter your choice (number): ")
    if choice == '0':
        print(indent_text("Exiting program.", color=Fore.YELLOW))
        print()
        return None
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(json_files):
            logger.info(f"Selected flashcard file: {json_files[idx]}")
            return json_files[idx]
        else:
            print(indent_text("Invalid choice. Please select a valid number.", color=Fore.RED))
            print()
            return None
    except ValueError:
        print(indent_text("Invalid input. Please enter a number.", color=Fore.RED))
        print()
        return None

def load_flashcards(file_path: Path) -> dict:
    """
    Loads flashcard data from a JSON file, using cache to avoid redundant file reads.

    Args:
        file_path (Path): Path to the flashcard JSON file.

    Returns:
        dict: Flashcard data loaded from the file or cache.
    """
    file_path = Path(file_path)
    if str(file_path) in CONFIG.JSON_CACHE:
        logger.debug(f"Loaded flashcards from cache: {file_path}")
        return CONFIG.JSON_CACHE[str(file_path)]

    if not file_path.exists():
        logger.error(f"Flashcard file not found: {file_path}")
        print(indent_text(f"Error: Flashcard file '{file_path}' not found.", color=Fore.RED))
        print()
        return {}

    try:
        with file_path.open('r', encoding='utf-8') as f:
            data = json.load(f)
            CONFIG.JSON_CACHE[str(file_path)] = data
            logger.info(f"Loaded flashcards from file: {file_path}")
            return data
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error in {file_path}: {e}")
        print(indent_text(f"Error decoding JSON from {file_path}: {e}", color=Fore.RED))
        print()
        return {}
    except IOError as e:
        logger.error(f"IO error reading {file_path}: {e}")
        print(indent_text(f"Error reading flashcards from file: {e}", color=Fore.RED))
        print()
        return {}

def generate_multiple_choice_options(flashcards: dict, correct_answer: str) -> List[str]:
    """
    Generates four multiple-choice options, including the correct answer.

    Args:
        flashcards (dict): Dictionary of questions and answers for the category.
        correct_answer (str): The correct answer to include in the options.

    Returns:
        List[str]: List of four options, with the correct answer included.
    """
    all_answers = [flashcards[q] if isinstance(flashcards[q], str) else flashcards[q]["answer"] for q in flashcards]
    all_answers = list(set(all_answers))
    if correct_answer in all_answers:
        all_answers.remove(correct_answer)
    
    options = [correct_answer]
    random.shuffle(all_answers)
    options.extend(all_answers[:3])
    random.shuffle(options)
    return options[:4]

def handle_question_input(answer_data: Union[str, Dict], is_multiple_choice: bool, mode: str, flashcards: dict) -> tuple:
    """
    Handles user input for a single question, supporting both open-ended and multiple-choice formats.

    Args:
        answer_data: Flashcard answer data (str or dict with answer/options).
        is_multiple_choice (bool): Whether the question is multiple-choice.
        mode (str): 'flashcard' or 'multiple_choice'.
        flashcards (dict): Dictionary of questions and answers for the category.

    Returns:
        tuple: (user_answer, correct_answer)
    """
    correct_answer = answer_data["answer"] if is_multiple_choice else answer_data

    if mode == "multiple_choice":
        options = generate_multiple_choice_options(flashcards, correct_answer)
        for i, option in enumerate(options, 1):
            print(indent_text(f"{i}. {option}", color=Fore.WHITE))
        print()
        user_input = get_user_input("Choose an option (number or 'q' to quit): ")
        if user_input == 'q':
            return 'q', correct_answer
        try:
            user_choice = int(user_input) - 1
            return options[user_choice] if 0 <= user_choice < len(options) else "", correct_answer
        except (ValueError, TypeError):
            return "", correct_answer
    else:
        user_answer = get_user_input("Your answer (or 'q' to quit): ")
        return user_answer, correct_answer

def run_quiz_session(category_name: str, flashcards: dict, session_results: dict, incorrect_questions: List[str], mode: str) -> bool:
    """
    Runs the main quiz session for a category.

    Args:
        category_name (str): Name of the category.
        flashcards (dict): Flashcard questions and answers.
        session_results (dict): Tracks correct/incorrect counts.
        incorrect_questions (list): Tracks questions answered incorrectly.
        mode (str): 'flashcard' or 'multiple_choice'.

    Returns:
        bool: True if session completed, False if user quit.
    """
    questions = list(flashcards.keys())
    if not questions:
        print(indent_text(f"No flashcards found in '{category_name}' category.", color=Fore.YELLOW))
        print()
        input(indent_text("Press Enter to return to the main menu...", color=Fore.GREEN))
        print()
        return True

    random.shuffle(questions)
    for question in questions:
        clear_screen()
        answer_data = flashcards[question]
        is_multiple_choice = isinstance(answer_data, dict) and "answer" in answer_data and "options" in answer_data

        print(indent_text(f"Question: {question}", color=Fore.CYAN))
        print()

        user_answer, correct_answer = handle_question_input(answer_data, is_multiple_choice, mode, flashcards)
        if user_answer == 'q':
            print(indent_text("Returning to category selection...", color=Fore.YELLOW))
            print()
            return False

        print(indent_text(f"Answer: {correct_answer}", color=Fore.MAGENTA))
        print()

        if mode == "multiple_choice":
            is_correct = user_answer == correct_answer
            print(indent_text(f"Your answer: {user_answer}", color=Fore.WHITE))
            print(indent_text(f"{'Correct!' if is_correct else 'Incorrect.'}", color=Fore.GREEN if is_correct else Fore.RED))
            print()
            session_results['correct' if is_correct else 'incorrect'] += 1
            if not is_correct:
                incorrect_questions.append(question)
            input(indent_text("Press Enter to continue...", color=Fore.GREEN))
            print()
        else:
            grade = get_user_input("Did you get it right? (y/n): ", valid_inputs=['y', 'n'])
            if grade == 'y':
                session_results['correct'] += 1
            else:
                session_results['incorrect'] += 1
                incorrect_questions.append(question)

    return True

def retry_incorrect_questions(flashcards: dict, session_results: dict, incorrect_questions: List[str], mode: str) -> None:
    """
    Handles retrying incorrect questions for additional practice.

    Args:
        flashcards (dict): Flashcard questions and answers.
        session_results (dict): Tracks correct/incorrect counts.
        incorrect_questions (list): Questions answered incorrectly.
        mode (str): 'flashcard' or 'multiple_choice'.
    """
    if not incorrect_questions:
        return
    input(indent_text("Press Enter to retry incorrect questions...", color=Fore.GREEN))
    print()
    for question in incorrect_questions[:]:
        clear_screen()
        answer_data = flashcards[question]
        is_multiple_choice = isinstance(answer_data, dict) and "answer" in answer_data and "options" in answer_data

        print(indent_text(f"Retry: {question}", color=Fore.CYAN))
        print()

        user_answer, correct_answer = handle_question_input(answer_data, is_multiple_choice, mode, flashcards)
        if user_answer == 'q':
            break

        print(indent_text(f"Answer: {correct_answer}", color=Fore.MAGENTA))
        print()

        if mode == "multiple_choice":
            is_correct = user_answer == correct_answer
            print(indent_text(f"Your answer: {user_answer}", color=Fore.WHITE))
            print(indent_text(f"{'Correct!' if is_correct else 'Incorrect.'}", color=Fore.GREEN if is_correct else Fore.RED))
            print()
            if is_correct:
                session_results['correct'] += 1
                session_results['incorrect'] -= 1
                incorrect_questions.remove(question)
            input(indent_text("Press Enter to continue...", color=Fore.GREEN))
            print()
        else:
            grade = get_user_input("Did you get it right this time? (y/n): ", valid_inputs=['y', 'n'])
            if grade == 'y':
                session_results['correct'] += 1
                session_results['incorrect'] -= 1
                incorrect_questions.remove(question)

def run_flashcards(category_name: str, flashcards: dict, score_file_path: Path, mode: str) -> None:
    """
    Runs a flashcard or multiple-choice quiz session for a given category.

    Args:
        category_name (str): Name of the flashcard category.
        flashcards (dict): Dictionary of questions and answers for the category.
        score_file_path (Path): Path to the score JSON file.
        mode (str): 'flashcard' or 'multiple_choice'.
    """
    session_results = {'correct': 0, 'incorrect': 0}
    incorrect_questions = []

    if not run_quiz_session(category_name, flashcards, session_results, incorrect_questions, mode):
        return

    retry_incorrect_questions(flashcards, session_results, incorrect_questions, mode)

    clear_screen()
    print(indent_text(f"🎯 You've completed '{category_name}' category in {mode.replace('_', ' ').capitalize()} mode!", color=Fore.CYAN))
    print()
    print(indent_text("Session Summary:", color=Fore.MAGENTA))
    print()
    print(indent_text(f"  ✔ Correct:     {session_results['correct']}", color=Fore.GREEN))
    print(indent_text(f"  ✘ Incorrect:   {session_results['incorrect']}", color=Fore.RED))
    print()

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    score_data = load_score_data(score_file_path)

    if category_name not in score_data:
        score_data[category_name] = []
    score_data[category_name].append(ScoreEntry(
        timestamp=timestamp,
        correct=session_results["correct"],
        incorrect=session_results["incorrect"],
        mode=mode
    ))

    save_score_data(score_data, score_file_path)
    input(indent_text("Press Enter to return to the main menu...", color=Fore.GREEN))
    print()

def main() -> None:
    """
    Main entry point for the FlashQuiz application, handling the main menu and program flow.
    """
    init()  # Initialize colorama for colored terminal output
    flashcards_file = Path(sys.argv[1]) if len(sys.argv) > 1 else choose_flashcards_file()
    if not flashcards_file:
        logger.info("No flashcard file selected, exiting")
        return

    base_filename = flashcards_file.stem
    score_file_path = Path(CONFIG.SCORE_FOLDER) / f"{base_filename}_scores.json"
    all_flashcards = load_flashcards(flashcards_file)

    if not all_flashcards:
        print(indent_text("No flashcard data loaded. Exiting.", color=Fore.RED))
        print()
        logger.warning("No flashcard data loaded")
        return

    # Main menu loop for selecting categories or viewing performance
    while True:
        clear_screen()
        print(indent_text("Welcome to Python Flashcards!", color=Fore.CYAN))
        print()
        print(indent_text(f"Flashcard Set: {flashcards_file.name}", color=Fore.MAGENTA))
        print()
        print(indent_text("Select a category to begin:", color=Fore.CYAN))
        print()

        categories = list(all_flashcards.keys())

        for i, category in enumerate(categories):
            print(indent_text(f"{i + 1}. {category} ({len(all_flashcards[category])} cards)", color=Fore.WHITE))
            print()

        print(indent_text(f"{len(categories) + 1}. View Performance History", color=Fore.WHITE))
        print()
        print(indent_text("0. Exit Game", color=Fore.WHITE))
        print()

        choice = get_user_input("Enter your choice (number): ")
        if choice == '0':
            print(indent_text("Exiting the game. Thanks for playing!", color=Fore.YELLOW))
            print()
            logger.info("User exited the game")
            break
        elif choice == str(len(categories) + 1):
            show_performance_history(score_file_path)
            input(indent_text("Press Enter to return to the main menu...", color=Fore.GREEN))
            print()
            continue
        try:
            index = int(choice) - 1
            if 0 <= index < len(categories):
                category_name = categories[index]
                clear_screen()
                print(indent_text(f"Selected category: {category_name}", color=Fore.CYAN))
                print()
                print(indent_text("Choose mode:", color=Fore.CYAN))
                print()
                print(indent_text("1. Flashcard Mode", color=Fore.WHITE))
                print(indent_text("2. Multiple Choice Mode", color=Fore.WHITE))
                print()
                mode_choice = get_user_input("Enter mode (1 or 2): ", valid_inputs=['1', '2'])
                if mode_choice is None:
                    input(indent_text("Press Enter to return to the main menu...", color=Fore.GREEN))
                    print()
                    continue
                mode = "flashcard" if mode_choice == '1' else "multiple_choice"
                input(indent_text(f"Starting '{category_name}' category in {mode.replace('_', ' ').capitalize()} mode... Press Enter to begin.", color=Fore.CYAN))
                print()
                run_flashcards(category_name, all_flashcards[category_name], score_file_path, mode)
            else:
                print(indent_text("Invalid choice. Try again.", color=Fore.RED))
                print()
                input(indent_text("Press Enter to continue...", color=Fore.GREEN))
                print()
        except (ValueError, TypeError):
            print(indent_text("Invalid input. Please enter a number.", color=Fore.RED))
            print()
            input(indent_text("Press Enter to continue...", color=Fore.GREEN))
            print()

if __name__ == '__main__':
    main()

    