import os
import pickle
from collections import UserDict
from datetime import date, datetime, timedelta
from functools import wraps

DATA_FILE = "addressbook.pkl"


class Field:
    """Базовое поле записи."""

    def __init__(self, value: str) -> None:
        self.value = value

    def __str__(self) -> str:
        return str(self.value)


class Name(Field):
    """Имя контакта."""


class Phone(Field):
    """Телефонный номер (ровно 10 цифр)."""

    def __init__(self, value: str) -> None:
        if not (value.isdigit() and len(value) == 10):
            raise ValueError("Phone number must contain exactly 10 digits.")
        super().__init__(value)


class Birthday(Field):
    """Дата рождения в формате DD.MM.YYYY."""

    def __init__(self, value: str) -> None:
        try:
            datetime.strptime(value, "%d.%m.%Y")
        except ValueError:
            raise ValueError("Invalid date format. Use DD.MM.YYYY")
        super().__init__(value)


class Record:
    """Запись контакта в адресной книге."""

    def __init__(self, name: str) -> None:
        self.name = Name(name)
        self.phones: list[Phone] = []
        self.birthday: Birthday | None = None

    def add_phone(self, phone_number: str) -> None:
        self.phones.append(Phone(phone_number))

    def find_phone(self, phone_number: str) -> Phone | None:
        for phone in self.phones:
            if phone.value == phone_number:
                return phone
        return None

    def remove_phone(self, phone_number: str) -> None:
        phone_for_remove = self.find_phone(phone_number)
        if phone_for_remove:
            self.phones.remove(phone_for_remove)

    def edit_phone(self, old_phone: str, new_phone: str) -> None:
        old_found = self.find_phone(old_phone)
        if not old_found:
            raise ValueError(f"Phone '{old_phone}' not found.")
        # Сначала валидируем и добавляем новый номер, чтобы не потерять старый при ошибке
        self.add_phone(new_phone)
        self.remove_phone(old_phone)

    def add_birthday(self, birthday: str) -> None:
        self.birthday = Birthday(birthday)

    def __str__(self) -> str:
        phones_str = "; ".join(p.value for p in self.phones) if self.phones else "no phones"
        birthday_str = f", birthday: {self.birthday.value}" if self.birthday else ""
        return f"Contact name: {self.name.value}, phones: {phones_str}{birthday_str}"


class AddressBook(UserDict):
    """Адресная книга с поддержкой поиска, удаления и ближайших дней рождения."""

    def add_record(self, record: Record) -> None:
        self.data[record.name.value] = record

    def find(self, name: str) -> Record | None:
        return self.data.get(name)

    def delete(self, name: str) -> None:
        if name in self.data:
            del self.data[name]

    def get_upcoming_birthdays(self) -> list[dict[str, str]]:
        """Возвращает поздравления на ближайшие 7 дней (включая сегодня) с переносом выходных."""
        today: date = datetime.today().date()
        end_date: date = today + timedelta(days=7)
        upcoming: list[dict[str, str]] = []

        for record in self.data.values():
            if record.birthday is None:
                continue

            parsed_bday = datetime.strptime(record.birthday.value, "%d.%m.%Y").date()
            year = today.year

            # Обработка 29 февраля для невисокосного целевого года
            try:
                birthday_this_year = parsed_bday.replace(year=year)
            except ValueError:
                birthday_this_year = date(year, 3, 1)

            # Если день рождения в этом году уже прошёл — смотрим на следующий год
            if birthday_this_year < today:
                next_year = year + 1
                try:
                    congratulation_date = parsed_bday.replace(year=next_year)
                except ValueError:
                    congratulation_date = date(next_year, 3, 1)
            else:
                congratulation_date = birthday_this_year

            if today <= congratulation_date <= end_date:
                # Суббота (5) -> +2 дня (понедельник), воскресенье (6) -> +1 день (понедельник)
                if congratulation_date.weekday() == 5:
                    congratulation_date += timedelta(days=2)
                elif congratulation_date.weekday() == 6:
                    congratulation_date += timedelta(days=1)

                upcoming.append(
                    {
                        "name": record.name.value,
                        "birthday": congratulation_date.strftime("%d.%m.%Y"),
                    }
                )

        return upcoming

    def __str__(self) -> str:
        if not self.data:
            return "Address book is empty."
        return "\n".join(str(record) for record in self.data.values())


def input_error(func):
    """Декоратор для перехвата ошибок пользовательского ввода и валидации."""

    @wraps(func)
    def inner(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ValueError as e:
            return str(e) if str(e) else "Invalid input value."
        except KeyError:
            return "Contact not found."
        except IndexError:
            return "Not enough arguments provided. Please check the command syntax."

    return inner


def parse_input(user_input: str) -> tuple[str, ...]:
    """Разбирает строку ввода на команду и аргументы."""
    parts = user_input.strip().split()
    if not parts:
        return ("",)
    cmd, *args = parts
    return (cmd.strip().lower(), *args)


@input_error
def add_contact(args: list[str], book: AddressBook) -> str:
    name, phone, *_ = args
    record = book.find(name)
    message = "Contact updated."
    if record is None:
        record = Record(name)
        book.add_record(record)
        message = "Contact added."
    if phone:
        record.add_phone(phone)
    return message


@input_error
def change_phone(args: list[str], book: AddressBook) -> str:
    name, old_phone, new_phone, *_ = args
    record = book.find(name)
    if record is None:
        raise KeyError
    record.edit_phone(old_phone, new_phone)
    return "Phone number updated."


@input_error
def show_phone(args: list[str], book: AddressBook) -> str:
    name, *_ = args
    record = book.find(name)
    if record is None:
        raise KeyError
    if not record.phones:
        return f"No phones found for {name}."
    return f"{name}: {'; '.join(p.value for p in record.phones)}"


@input_error
def show_all(book: AddressBook) -> str:
    return str(book)


@input_error
def add_birthday(args: list[str], book: AddressBook) -> str:
    name, birthday_str, *_ = args
    record = book.find(name)
    if record is None:
        raise KeyError
    record.add_birthday(birthday_str)
    return "Birthday added."


@input_error
def show_birthday(args: list[str], book: AddressBook) -> str:
    name, *_ = args
    record = book.find(name)
    if record is None:
        raise KeyError
    if record.birthday is None:
        return f"Birthday is not set for {name}."
    return f"{name}'s birthday: {record.birthday.value}"


@input_error
def birthdays(book: AddressBook) -> str:
    upcoming = book.get_upcoming_birthdays()
    if not upcoming:
        return "No upcoming birthdays in the next 7 days."
    return "\n".join(f"{item['name']}: {item['birthday']}" for item in upcoming)


def save_data(book: AddressBook, filename: str = DATA_FILE) -> None:
    tmp_name = filename + ".tmp"
    with open(tmp_name, "wb") as file:
        pickle.dump(book, file)
    os.replace(tmp_name, filename)


def load_data(filename: str = DATA_FILE) -> AddressBook:
    try:
        with open(filename, "rb") as file:
            book = pickle.load(file)
        if not isinstance(book, AddressBook):
            raise TypeError("unexpected data in file")
        return book
    except FileNotFoundError:
        return AddressBook()
    except Exception as e:
        os.replace(filename, filename + ".corrupt")
        print(f"Не удалось загрузить '{filename}' ({e}), начинаем с пустой книги.")
        return AddressBook()


def main() -> None:
    book = load_data()
    print("Welcome to the assistant bot!")

    try:
        while True:
            try:
                user_input = input("Enter a command: ")
            except (EOFError, KeyboardInterrupt):
                print()
                print("Good bye!")
                break
            command, *args = parse_input(user_input)

            if command in ["close", "exit"]:
                print("Good bye!")
                break
            elif command == "hello":
                print("How can I help you?")
            elif command == "add":
                print(add_contact(args, book))
            elif command == "change":
                print(change_phone(args, book))
            elif command == "phone":
                print(show_phone(args, book))
            elif command == "all":
                print(show_all(book))
            elif command == "add-birthday":
                print(add_birthday(args, book))
            elif command == "show-birthday":
                print(show_birthday(args, book))
            elif command == "birthdays":
                print(birthdays(book))
            else:
                print("Invalid command.")
    finally:
        save_data(book)


if __name__ == "__main__":
    main()
