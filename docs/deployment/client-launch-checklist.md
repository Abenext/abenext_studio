# Client launch checklist

Copy this list for each client. "Client" items need the client's written confirmation.

## 1. Agreed with the client

- [ ] Pages, languages and who writes the texts
- [ ] Logo, colours and pictures, with the right to use them (client)
- [ ] Names, figures and testimonials the client allows on the website (client). Nothing is invented
- [ ] Contact email, phone and address to show, and who receives enquiries (client)
- [ ] The domain, and who can change its DNS records
- [ ] The addresses of the old website that must keep working
- [ ] Analytics: none, Plausible or Google Analytics 4. Google Analytics sets cookies, and Studio has no consent banner yet
- [ ] Privacy and legal texts (client)

## 2. Set-up

- [ ] Site on the client-website bench ([`hosting-guide.md`](hosting-guide.md))
- [ ] Studio users with the smallest role they need: Content Editor for texts, Website Publisher for publishing
- [ ] Outgoing email account, tested
- [ ] Daily backups with files, copied off the server
- [ ] Studio licence for this site, activated on Studio's Licence page. The code works once, within 24 hours

## 3. The website

- [ ] No sample content left (publishing refuses it)
- [ ] Every page has a title, a search description and one main heading
- [ ] Pictures have alternative text
- [ ] Primary domain, business name, organisation logo and social links filled in
- [ ] Redirects for the old website's addresses. `/about` and `/contact` can't be redirected (K39)
- [ ] Read on a phone, a tablet and a computer
- [ ] Preview shown to the client, and publishing approved in writing (client). Previews need a Studio login (K22)

## 4. Going live

- [ ] Published, and "Serve the published website" set to **Studio pages and home page**
- [ ] DNS changed; **Check domain** is all green for the domain and its www address
- [ ] No line says `FIX` in:

```bash
bench --site <domain> execute abenext_studio.upgrade.readiness
```

- [ ] Enquiry form sent once: the enquiry is in Studio, and the email arrived
- [ ] `https://<domain>/robots.txt` and `/sitemap.xml` open and show the right domain
- [ ] Three old addresses tried: each leads to the right page

## 5. Handover

- [ ] The client can log in, change a text and publish it
- [ ] The client knows how to restore an earlier publication
- [ ] Sitemap submitted in Google Search Console, if the client uses it
- [ ] Checked again after a week: enquiries, errors in Desk's Error Log, backups
