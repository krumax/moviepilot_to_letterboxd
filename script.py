import requests
import collections
collections.Callable = collections.abc.Callable
from bs4 import BeautifulSoup
import csv
import json
import re
import math


LOGIN_URL = "https://www.moviepilot.de/login?next="
SESSION_POST_URL = "https://www.moviepilot.de/api/session"

MOVIE_URL = (
    "https://www.moviepilot.de/users/{user}/rated/movies"
    "?layout=simple&order=rating&itemsPerPage=48&page={page}"
)

CSV_COLUMNS = ("Title", "Year", "Directors", "Rating", "WatchedDate")


def create_csv(user):
    """Create the CSV file."""
    with open(f"{user}.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(CSV_COLUMNS)


def write_movie(user, movie):
    """Write one movie to the CSV file."""
    with open(f"{user}.csv", "a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow((
            movie["title"],
            movie["year"],
            movie["directors"],
            movie["rating"],
            movie["watched_date"]
        ))


def parse_movie(movie_data):
    """Extract movie information."""
    title = movie_data.get("title")

    # Extract rating date
    watched_date = movie_data.get("dateOfRating")
    if watched_date:
        watched_date = watched_date[:10]

    # Extract release year
    meta = movie_data.get("metaYearAndCountry", "")
    year_match = re.search(r"\b(19|20)\d{2}\b", meta)
    year = year_match.group(0) if year_match else None

    # Extract directors
    summary = movie_data.get("summary", "")
    soup = BeautifulSoup(summary, "html.parser")

    directors = [
        tag.get_text(strip=True)
        for tag in soup.select('[itemprop="director"] [itemprop="name"]')
    ]
    directors = ", ".join(dict.fromkeys(directors))

    # Convert rating to Letterboxd's half-star scale
    rating_data = movie_data.get("rating") or {}
    rating_value = rating_data.get("value")

    if rating_value is None:
        rating = None
    else:
        rating_raw = rating_value / 20
        rating = math.floor(rating_raw * 2 + 0.5) / 2

    if not title or not year or rating is None:
        return None

    return {
        "title": title,
        "year": year,
        "directors": directors,
        "rating": rating,
        "watched_date": watched_date
    }


def scrape_movies(user, movies):
    """Parse and export a list of movies."""
    count = 0

    for movie_data in movies:
        movie = parse_movie(movie_data)

        if movie is None:
            print("Skipping incomplete movie:", movie_data.get("title"))
            continue

        write_movie(user, movie)
        count += 1

    return count


def get_movies(session, user):
    """Download all rated movie pages."""
    page = 1
    total_movies = 0
    pages_count = None

    while True:
        url = MOVIE_URL.format(user=user, page=page)
        response = session.get(url)

        print(f"\n--- Page {page} ---")
        print("HTTP Status:", response.status_code)

        if response.status_code != 200:
            print("Request failed:", response.text[:500])
            break

        soup = BeautifulSoup(response.text, "html.parser")
        next_data = soup.find("script", {"id": "__NEXT_DATA__"})

        if not next_data:
            print("ERROR: __NEXT_DATA__ not found!")
            break

        try:
            data = json.loads(next_data.get_text())
            page_props = data["props"]["initialProps"]["pageProps"]
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            print("ERROR: Could not read page data:", error)
            break

        if page_props.get("viewType") != "rated":
            print("ERROR: This is not a rated movies page!")
            break

        if page_props.get("itemType") != "movies":
            print("ERROR: This is not a movie list!")
            break

        if pages_count is None:
            pages_count = page_props.get("pagesCount", 1)
            print("Total movies:", page_props.get("itemsCount"))
            print("Total pages:", pages_count)

        movies = page_props.get("items", [])

        if not movies:
            print("No more movies found.")
            break

        count = scrape_movies(user, movies)
        total_movies += count

        print("Movies on this page:", count)
        print("Movies exported:", total_movies)

        if page >= pages_count:
            break

        page += 1

    print("\n========== EXPORT FINISHED ==========")
    print("Total movies exported:", total_movies)


def get_mp_login():
    return input("Moviepilot login: ")


def get_mp_password():
    return input("Moviepilot password: ")


def login_to_moviepilot():
    """Create an authenticated session."""
    session = requests.Session()

    response = session.get(LOGIN_URL)
    print("Login page:", response.status_code)

    username = get_mp_login()
    password = get_mp_password()

    payload = {
        "username": username,
        "password": password
    }

    response = session.post(SESSION_POST_URL, data=payload)

    print("Login status:", response.status_code)
    print("Login URL:", response.url)
    print("Cookies:", len(session.cookies))

    return session


def get_user():
    user = input("Moviepilot profile permalink: ").lower().strip()

    print("Exporting profile:", user)
    print("Output file:", f"{user}.csv")

    return user


def main():
    session = login_to_moviepilot()
    user = get_user()

    create_csv(user)
    get_movies(session, user)


if __name__ == "__main__":
    main()
