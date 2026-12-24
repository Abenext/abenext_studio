# Writing help from AI

People who write in Studio can ask an AI service for texts: for a section, a product or other record, or a page's
search result. They see old and new next to each other and choose what goes into the draft. **It's off until a key is
set**, and nothing is ever saved or published by itself.

## Who pays: two ways

1. **The website's owner.** In Studio, **Integrations → Writing help from AI → Set up**: choose Google Gemini or
   Anthropic Claude and enter a key from an account with that service. The service sends the bill to that account.
2. **You, for the websites you host.** Add this to a site's `site_config.json`, or to `sites/common_site_config.json`
   for every site of the bench. Edit the file in an editor, so the key doesn't stay in the terminal's history:

```json
"studio_ai": {"provider": "Google Gemini", "key": "…", "daily_limit": 50}
```

   `provider` is `Google Gemini` or `Anthropic Claude`. `model` is optional. The limit is per website and day.
   Customers can't see or change any of it, and they still switch the help on and describe their business themselves.
   Remove the entry to end it.

On Google's free plan, Google may use what is sent to improve its products. Check the service's current terms, and use
an account with billing for clients.

## What is sent, and what is kept

- **Sent:** the texts being worked on, the person's notes, "About the business", the website's name and where the
  text stands. For a search result, also that page's texts.
- **Never sent:** enquiries, people's details, and data that only ERPNext has.
- **Kept on the site:** who asked, when, and how many tokens, for 90 days. No texts.

## What Studio checks

- Numbers, links and email addresses that the person never wrote are pointed out, and that suggestion isn't ticked.
  Other made-up claims can't be recognised by a program, so **somebody must read every text**.
- Key figures, prices, legal texts, menus, link targets and names of clients are never offered to the AI.
