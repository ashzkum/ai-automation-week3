
import requests
import json
import time

from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, parse_qs
from langchain_core.documents import Document


# Step 1: Define the main website URL

BASE_URL = "https://www.tn.gov.in/scheme_list.php?dep_id=Mg=="


# Step 2: Create a reusable session

session = requests.Session()

session.headers.update({
    "User-Agent": "KG-RAG-Learning/1.0"
})


# Step 3: Extract all scheme links

def get_scheme_links():

    response = session.get(BASE_URL, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")

    scheme_links = []
    seen_urls = set()

    for link in soup.find_all("a", href=True):

        href = link["href"]

        if "scheme_details.php?id=" in href:

            name = " ".join(link.get_text().split())
            url = urljoin(response.url, href)

            if name and url not in seen_urls:

                scheme_links.append({
                    "name": name,
                    "url": url
                })

                seen_urls.add(url)

    return scheme_links


# Step 4: Load and clean individual scheme details

def load_scheme(scheme):

    response = session.get(scheme["url"], timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")

    # Remove unnecessary HTML elements

    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()

    # Extract readable text

    raw_text = soup.get_text(separator="\n", strip=True)

    lines = [
        " ".join(line.split())
        for line in raw_text.splitlines()
        if line.strip()
    ]

    clean_text = "\n".join(lines)

    # Identify the scheme-specific section

    start_marker = "Concerned Department:"
    end_marker = "Content owned and Maintained by"

    start_index = clean_text.find(start_marker)

    if start_index == -1:
        raise ValueError("Scheme details section not found")

    end_index = clean_text.find(end_marker, start_index)

    if end_index == -1:
        end_index = len(clean_text)

    scheme_content = clean_text[start_index:end_index].strip()

    # Validate extracted content

    if "Scheme Title/Name:" not in scheme_content:
        raise ValueError("Scheme title field not found")

    # Extract scheme ID from URL

    scheme_id = parse_qs(
        urlparse(scheme["url"]).query
    ).get("id", [""])[0]

    # Create LangChain Document

    document = Document(
        page_content=scheme_content,
        metadata={
            "source": scheme["url"],
            "scheme_name": scheme["name"],
            "scheme_id": scheme_id
        }
    )

    return document


# Step 5: Main execution

def main():

    scheme_links = get_scheme_links()

    print("Total scheme links found:", len(scheme_links))

    documents = []
    failed_schemes = []

    # Visit each scheme detail page

    for index, scheme in enumerate(scheme_links, start=1):

        print(
            f"\n[{index}/{len(scheme_links)}] "
            f"Loading: {scheme['name']}"
        )

        try:

            document = load_scheme(scheme)

            documents.append(document)

            print("Status: Success")

        except (requests.RequestException, ValueError) as error:

            print("Status: Failed")
            print("Error:", error)

            failed_schemes.append({
                "name": scheme["name"],
                "url": scheme["url"],
                "error": str(error)
            })

        # Avoid sending too many requests at once

        time.sleep(2)

    # Step 6: Convert documents into JSON format

    data = [
        {
            "page_content": doc.page_content,
            "metadata": doc.metadata
        }
        for doc in documents
    ]

    # Step 7: Save successful documents

    with open("all_schemes.json", "w", encoding="utf-8") as file:

        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4
        )

    # Step 8: Save failed schemes

    with open("failed_schemes.json", "w", encoding="utf-8") as file:

        json.dump(
            failed_schemes,
            file,
            ensure_ascii=False,
            indent=4
        )

    # Step 9: Display summary

    print("\n" + "=" * 50)
    print("DOCUMENT LOADING COMPLETED")
    print("=" * 50)

    print("Total schemes:", len(scheme_links))
    print("Successfully loaded:", len(documents))
    print("Failed schemes:", len(failed_schemes))
    print("Data saved to: all_schemes.json")


if __name__ == "__main__":
    main()
