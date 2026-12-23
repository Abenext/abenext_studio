# Client launch checklist

Copy this list for each client. "Client" items need the client's written confirmation.

## 1. Agreed with the client

- [ ] Pages, the website's language (one per website) and who writes the texts. For Arabic or Urdu, a native speaker reads every page and the form's labels
- [ ] Logo (SVG with outlined text if possible), colours and pictures, with the right to use them (client)
- [ ] The brand's font files, if it isn't in Studio's list, with a licence that allows use on a website (client)
- [ ] Names, figures and testimonials the client allows on the website (client). Nothing is invented
- [ ] Contact email, phone and address to show, and who receives enquiries (client)
- [ ] The domain, and who can change its DNS records
- [ ] The addresses of the old website that must keep working
- [ ] Analytics: none, Plausible or Google Analytics 4. With Google Analytics, choose the privacy page the cookie banner links to, then accept once on the live website and check that the visit shows in Google Analytics
- [ ] Privacy and legal texts (client)

## 2. Set-up

- [ ] Site on the client-website bench ([`hosting-guide.md`](hosting-guide.md))
- [ ] Studio users with the smallest role they need: Content Editor for texts, Website Publisher for publishing
- [ ] Outgoing email account, tested
- [ ] Daily backups with files, copied off the server
- [ ] Studio licence for this site, activated on Studio's Licence page. The code works once, within 24 hours
- [ ] With ERPNext products: the price list and warehouse to show (client, in writing), and whether prices include tax. Turn on **Products from ERPNext** in Integrations, then compare three products with ERPNext

## 3. The website

- [ ] No sample content left (publishing refuses it)
- [ ] Every page has a title, a search description and one main heading
- [ ] Pictures have alternative text
- [ ] Primary domain, business name, organisation logo and social links filled in
- [ ] Redirects for the old website's addresses.
- [ ] Read on a phone, a tablet and a computer
- [ ] Preview shown to the client, and publishing approved in writing (client). Use **Client review**: the client comments and approves there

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
