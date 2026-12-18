"""Backend wording in Bangla and English: errors, WhatsApp replies, PDF and Excel labels."""
from decimal import Decimal

T: dict[str, tuple[str, str]] = {
    # key: (bn, en)
    # --- errors ---
    "err.bad_login": ("ফোন/ইমেইল বা পাসওয়ার্ড ভুল", "Wrong phone/email or password"),
    "err.too_many": ("অনেকবার ভুল হয়েছে। ৫ মিনিট পরে চেষ্টা করুন", "Too many attempts. Try again in 5 minutes"),
    "err.not_logged_in": ("আগে লগইন করুন", "Please log in first"),
    "err.forbidden": ("এই কাজের অনুমতি আপনার নেই", "You do not have permission for this"),
    "err.tenant_off": ("এই গদির অ্যাকাউন্ট বন্ধ আছে", "This company account is turned off"),
    "err.not_found": ("খুঁজে পাওয়া যায়নি", "Not found"),
    "err.customer_required": ("কাস্টমার বাছাই করুন", "Choose a customer"),
    "err.product_required": ("সুতা বাছাই করুন", "Choose a yarn product"),
    "err.qty": ("কত বস্তা লিখুন (০-এর বেশি)", "Enter the number of bags (more than 0)"),
    "err.rate": ("প্রতি পাউন্ডের দর লিখুন (০-এর বেশি)", "Enter the rate per lb (more than 0)"),
    "err.amount": ("টাকার পরিমাণ ০-এর বেশি হতে হবে", "Amount must be more than 0"),
    "err.paid_over": ("জমা টাকা মোট বিলের বেশি হতে পারে না", "Paid amount cannot be more than the bill"),
    "err.cheque": ("চেক নম্বর ও তারিখ লিখুন", "Enter the cheque number and date"),
    "err.too_big": ("সংখ্যাটা অনেক বড়", "That number is too large"),
    "err.stock": ("স্টকে মাত্র {have} বস্তা আছে, {need} বস্তা লাগবে", "Only {have} bags in stock, {need} needed"),
    "err.stock_reverse": ("এই মাল বিক্রি হয়ে গেছে, তাই স্টক-ইন বাতিল করা যাবে না",
                          "This stock is already sold, so the stock-in cannot be reversed"),
    "err.not_pending": ("এই এন্ট্রি আর অপেক্ষায় নেই", "This entry is no longer waiting for approval"),
    "err.not_posted": ("শুধু পোস্ট হওয়া এন্ট্রি বাতিল করা যায়", "Only a posted entry can be reversed"),
    "err.phone": ("সঠিক বাংলাদেশি মোবাইল নম্বর দিন (01XXXXXXXXX)", "Enter a valid Bangladesh mobile number (01XXXXXXXXX)"),
    "err.duplicate": ("এই ফোন, ইমেইল বা কোড আগে থেকেই আছে", "This phone, email or code already exists"),
    "err.file_type": ("শুধু .xlsx বা .csv ফাইল দিন", "Only .xlsx or .csv files are allowed"),
    "err.file_big": ("ফাইল {mb} MB-এর বেশি", "File is larger than {mb} MB"),
    "err.file_read": ("ফাইলটা পড়া যাচ্ছে না। নমুনা ফাইল ব্যবহার করুন", "Could not read the file. Please use the sample template"),
    "err.no_name_col": ("ফাইলে 'Name' কলাম নেই", "The file has no 'Name' column"),
    "err.audio_type": ("অডিও ফাইল দিন (.ogg, .mp3, .wav, .m4a)", "Send an audio file (.ogg, .mp3, .wav, .m4a)"),
    "err.self_lock": ("নিজের অ্যাকাউন্ট বন্ধ বা ভূমিকা বদলানো যাবে না", "You cannot turn off or change the role of your own account"),
    "err.no_phone": ("এই কাস্টমারের ফোন নম্বর নেই", "This customer has no phone number"),
    "err.no_due": ("এই কাস্টমারের কোনো বাকি নেই", "This customer has nothing due"),
    "err.mock_only": ("সিমুলেটর শুধু mock মোডে চলে", "The simulator works only in mock mode"),
    "err.invalid": ("তথ্য ঠিক নেই: {field}", "Invalid value: {field}"),
    "err.password": ("পাসওয়ার্ড অন্তত ৮ অক্ষরের হতে হবে", "Password must be at least 8 characters"),
    "err.credentials_required": ("WhatsApp সেটআপ অসম্পূর্ণ", "WhatsApp setup is incomplete"),
    # --- types, methods, status ---
    "type.OPENING_BALANCE": ("আগের বাকি", "Opening balance"),
    "type.CREDIT_SALE": ("বাকিতে বিক্রি", "Credit sale"),
    "type.CASH_SALE": ("নগদ বিক্রি", "Cash sale"),
    "type.PAYMENT_RECEIVED": ("টাকা জমা", "Payment received"),
    "type.STOCK_IN": ("মাল এসেছে", "Stock in"),
    "type.REVERSAL": ("বাতিল এন্ট্রি", "Reversal"),
    "method.CASH": ("নগদ", "Cash"), "method.BANK": ("ব্যাংক", "Bank"), "method.RTGS": ("RTGS", "RTGS"),
    "method.CHEQUE": ("চেক", "Cheque"), "method.BKASH": ("বিকাশ", "bKash"), "method.NAGAD": ("নগদ অ্যাপ", "Nagad"),
    "status.POSTED": ("পোস্ট হয়েছে", "Posted"), "status.REVERSED": ("বাতিল", "Reversed"),
    "status.CANCELLED": ("বাদ", "Cancelled"),
    "status.PENDING_OWNER_APPROVAL": ("অনুমোদনের অপেক্ষায়", "Waiting for approval"),
    "status.PENDING_USER_CONFIRM": ("নিশ্চিতের অপেক্ষায়", "Waiting for confirmation"),
    # --- labels (PDF, Excel, WhatsApp) ---
    "l.customer": ("কাস্টমার", "Customer"), "l.phone": ("ফোন", "Phone"), "l.area": ("এলাকা", "Area"),
    "l.company": ("প্রতিষ্ঠান", "Company"), "l.address": ("ঠিকানা", "Address"),
    "l.opening": ("আগের বাকি", "Opening Balance"), "l.total_sales": ("মোট বিক্রি", "Total Sales"),
    "l.total_received": ("মোট জমা", "Total Received"), "l.remaining": ("বর্তমান বাকি", "Remaining Due"),
    "l.overdue": ("মেয়াদ পার", "Overdue Due"), "l.credit_limit": ("বাকির সীমা", "Credit Limit"),
    "l.last_payment": ("শেষ জমার তারিখ", "Last Payment Date"), "l.date": ("তারিখ", "Date"),
    "l.voucher": ("ভাউচার নং", "Voucher #"), "l.description": ("বিবরণ", "Description"),
    "l.debit": ("বিক্রি / বাকি (Debit)", "Debit / Sale"), "l.credit": ("জমা (Credit)", "Credit / Received"),
    "l.running": ("চলতি বাকি", "Running Balance"), "l.method": ("পেমেন্ট মাধ্যম", "Payment Method"),
    "l.notes": ("নোট", "Notes"), "l.product": ("সুতা", "Product"), "l.bags": ("বস্তা", "Bags"),
    "l.weight": ("ওজন (পাউন্ড)", "Weight (lbs)"), "l.rate": ("দর / পাউন্ড", "Rate / lb"),
    "l.gross": ("মোট বিল", "Gross Amount"), "l.paid": ("জমা", "Received"), "l.due": ("বাকি", "Due"),
    "l.due_date": ("পরিশোধের তারিখ", "Due Date"), "l.amount": ("টাকা", "Amount"), "l.type": ("ধরন", "Type"),
    "l.total": ("মোট", "Total"), "l.not_due": ("মেয়াদ হয়নি", "Not Yet Due"),
    "l.days": ("দিন", "Days"), "l.stock_bags": ("স্টক (বস্তা)", "Stock (bags)"),
    "l.stock_lbs": ("স্টক (পাউন্ড)", "Stock (lbs)"), "l.cheque_no": ("চেক নং", "Cheque #"),
    "l.period": ("সময়কাল", "Period"), "l.all_time": ("সব সময়", "All time"), "l.printed": ("তৈরি", "Generated"),
    "l.signature": ("কর্তৃপক্ষের স্বাক্ষর", "Authorised signature"), "l.receiver": ("গ্রহীতার স্বাক্ষর", "Receiver's signature"),
    "l.item": ("বিষয়", "Item"), "l.walk_in": ("খুচরা ক্রেতা", "Walk-in customer"),
    "l.balance_after": ("এখন মোট বাকি", "Total balance now"),
    "l.opening_row": ("পূর্বের জের", "Balance brought forward"),
    "doc.challan": ("চালান / বিল", "Challan / Invoice"), "doc.receipt": ("টাকা প্রাপ্তির রসিদ", "Payment Receipt"),
    "doc.stock_in": ("মাল গ্রহণ রসিদ", "Stock Received Note"), "doc.reversal": ("বাতিল ভাউচার", "Reversal Voucher"),
    "doc.opening": ("আগের বাকির ভাউচার", "Opening Balance Voucher"), "doc.statement": ("কাস্টমার স্টেটমেন্ট", "Customer Statement"),
    "r.summary": ("জমা-বাকি সারাংশ", "Received & Remaining Summary"),
    "r.register": ("বিক্রি ও আদায় রেজিস্টার", "Sales & Collection Register"),
    "r.aging": ("মেয়াদ পার বাকির হিসাব", "Overdue Aging Report"),
    "s.summary": ("সারাংশ", "Summary"), "s.sales": ("বিক্রি", "Sales"), "s.payments": ("টাকা জমা", "Payments Received"),
    "s.stock": ("স্টক", "Stock"),
    # --- customer import template ---
    "i.name": ("নাম (Name)", "Name"), "i.name_bn": ("নাম বাংলা (Name Bangla)", "Name (Bangla)"),
    "i.phone": ("ফোন (Phone)", "Phone"), "i.company": ("প্রতিষ্ঠান (Company)", "Company"),
    "i.area": ("এলাকা (Area)", "Area"), "i.credit_limit": ("বাকির সীমা (Credit Limit)", "Credit Limit"),
    "i.terms": ("কত দিনের বাকি (Payment Terms Days)", "Payment Terms Days"),
    "i.opening": ("আগের বাকি (Opening Balance)", "Opening Balance"), "i.notes": ("নোট (Notes)", "Notes"),
    "i.error": ("সমস্যা (Error)", "Error"), "i.row": ("লাইন (Row)", "Row"),
    "iv.name": ("নাম নেই", "Name is missing"), "iv.phone": ("ফোন নম্বর ভুল", "Phone number is not valid"),
    "iv.number": ("{field}: সংখ্যা ঠিক নেই", "{field}: not a valid number"),
    "iv.negative": ("{field}: ০-এর কম হবে না", "{field}: cannot be below 0"),
    "iv.no_phone": ("ফোন নেই, রিমাইন্ডার যাবে না", "No phone, reminders will not be sent"),
    "iv.no_area": ("এলাকা নেই", "Area is missing"),
    "iv.dup_phone": ("এই ফোন আগে থেকেই আছে: {name}", "Phone already exists: {name}"),
    "iv.dup_name": ("প্রায় একই নাম আছে: {name}", "Similar name exists: {name}"),
    "iv.dup_file": ("এই ফাইলে একই ফোন আগে এসেছে (লাইন {row})", "Same phone appears earlier in this file (row {row})"),
    # --- WhatsApp ---
    "w.unregistered": ("আসসালামু আলাইকুম। আপনার নম্বরটি KothaKhata-তে যোগ করা নেই। আপনার মালিককে নম্বরটি যোগ করতে বলুন।",
                       "Hello. Your number is not registered with KothaKhata. Please ask your admin to add it."),
    "w.role_denied": ("দুঃখিত, এই কাজের অনুমতি আপনার নেই। আপনি স্টক-ইন ও স্টক দেখার কাজ করতে পারবেন।",
                      "Sorry, you are not allowed to do this. You can record stock-in and check stock."),
    "w.unknown": ("বুঝতে পারিনি। এভাবে বলুন:\n• রিফাত কে বাদশা ৩০ কম্বড ২০ বস্তা, দর ৩৩৮, ১৫ দিন বাকি\n• রিফাত ৫০ হাজার টাকা জমা দিছে\n• রিফাতের বাকি কত?",
                  "I did not understand. Try:\n• Rifat ke Badsha 30 combed 20 bag, dor 338, 15 din baki\n• Rifat 50 hajar taka joma dise\n• Rifat-er baki koto?"),
    "w.only_text": ("শুধু ভয়েস বা লেখা মেসেজ পাঠান।", "Please send a voice note or a text message."),
    "w.ai_down": ("এই মুহূর্তে মেসেজ পড়া যাচ্ছে না। একটু পরে আবার পাঠান, বা ড্যাশবোর্ড থেকে এন্ট্রি করুন।",
                  "I cannot read messages right now. Please try again shortly, or use the dashboard."),
    "w.voice_needs_key": ("ভয়েস বুঝতে GEMINI_API_KEY লাগবে। এখন লিখে পাঠান।",
                          "Voice notes need GEMINI_API_KEY. Please type your message for now."),
    "w.party_missing": ("কোন পার্টি? নামটা সহ আবার পাঠান।", "Which customer? Please send again with the name."),
    "w.party_none": ("\"{q}\" নামে কোনো কাস্টমার পাইনি। সঠিক নাম দিয়ে আবার পাঠান।",
                     "No customer found for \"{q}\". Please send again with the correct name."),
    "w.party_pick": ("\"{q}\" বলতে কাকে বোঝাচ্ছেন?", "Who do you mean by \"{q}\"?"),
    "w.product_none": ("কোন সুতা বুঝতে পারিনি। ব্র্যান্ড ও কাউন্ট সহ আবার পাঠান (যেমন: Badsha 30 combed)।",
                       "I could not tell which yarn. Send again with brand and count (e.g. Badsha 30 combed)."),
    "w.product_pick": ("কোন সুতা?", "Which yarn?"),
    "w.qty_missing": ("কত বস্তা? সংখ্যা সহ আবার পাঠান।", "How many bags? Please send again with the number."),
    "w.rate_missing": ("দর কত? প্রতি পাউন্ডের দর সহ আবার পাঠান।", "What rate? Please send again with the rate per lb."),
    "w.amount_missing": ("কত টাকা? পরিমাণ সহ আবার পাঠান।", "How much? Please send again with the amount."),
    "w.unit": ("শুধু বস্তায় হিসাব করি। কত বস্তা সেটা লিখে আবার পাঠান।", "I count in bags only. Please send again with the number of bags."),
    "w.check": ("ঠিক আছে কিনা দেখুন", "Please check"),
    "w.needs_owner": ("⚠️ সীমা {limit}-এর বেশি। মালিকের অনুমোদন লাগবে।", "⚠️ Above the {limit} limit. Owner approval is needed."),
    "w.over_credit": ("⚠️ বাকির সীমা {limit} পার হবে", "⚠️ This goes over the credit limit of {limit}"),
    "w.default_rate": ("ℹ️ দর বলেননি, তাই আগে থেকে সেট করা দর ধরা হয়েছে", "ℹ️ No rate given, so the saved default rate is used"),
    "w.low_conf": ("⚠️ পুরোটা পরিষ্কার শোনা যায়নি, ভালো করে মিলিয়ে নিন", "⚠️ Not fully clear, please check carefully"),
    "w.b_confirm": ("✅ ঠিক আছে", "✅ Confirm & Post"), "w.b_cancel": ("❌ বাতিল", "❌ Cancel"),
    "w.b_approve": ("✅ অনুমোদন দিন", "✅ Approve & Post"), "w.b_reject": ("❌ না", "❌ Reject"),
    "w.posted": ("✅ হিসাবে উঠেছে। ভাউচার: {v}", "✅ Posted. Voucher: {v}"),
    "w.cancelled": ("বাতিল করা হয়েছে। কিছু পোস্ট হয়নি।", "Cancelled. Nothing was posted."),
    "w.expired": ("সময় শেষ (৩০ মিনিট)। আবার পাঠান।", "This expired after 30 minutes. Please send it again."),
    "w.done_already": ("এটা আগেই শেষ হয়েছে।", "This has already been handled."),
    "w.sent_owner": ("মালিকের কাছে অনুমোদনের জন্য পাঠানো হয়েছে। অনুমোদন হলে জানাব।", "Sent to the owner for approval. I will tell you the result."),
    "w.owner_ask": ("🔔 {who} একটি এন্ট্রি পাঠিয়েছেন। অনুমোদন দেবেন?", "🔔 {who} sent an entry. Do you approve?"),
    "w.approved": ("✅ মালিক অনুমোদন দিয়েছেন। ভাউচার: {v}", "✅ The owner approved it. Voucher: {v}"),
    "w.rejected": ("❌ মালিক অনুমোদন দেননি। কিছু পোস্ট হয়নি।\n{sum}", "❌ The owner rejected it. Nothing was posted.\n{sum}"),
    "w.reject_ok": ("বাদ দেওয়া হয়েছে।", "Rejected."),
    "w.stock_line": ("{p}: {bags} বস্তা ({lbs} পাউন্ড)", "{p}: {bags} bags ({lbs} lbs)"),
    "w.stock_none": ("কোনো সুতা পাওয়া যায়নি।", "No yarn found."),
    "w.reminder": ("আসসালামু আলাইকুম {name},\n{tenant}-এ আপনার বর্তমান বাকি {due}{over}। সুবিধামতো পরিশোধ করলে কৃতজ্ঞ থাকব। ধন্যবাদ।",
                   "Dear {name},\nYour current balance with {tenant} is {due}{over}. We would be grateful for payment at your convenience. Thank you."),
    "w.reminder_over": (" (এর মধ্যে {a} মেয়াদ পার)", " ({a} of it is overdue)"),
    "w.digest": ("🌙 আজকের হিসাব ({date})", "🌙 Today's summary ({date})"),
    "w.d_sales": ("বিক্রি", "Sales"), "w.d_cash": ("নগদ জমা", "Cash received"), "w.d_other": ("ব্যাংক/অন্য জমা", "Bank/other received"),
    "w.d_new_baki": ("নতুন বাকি", "New credit"), "w.d_overdue": ("সবচেয়ে বেশি মেয়াদ পার", "Top overdue"),
    "w.d_low": ("স্টক কম", "Low stock"), "w.d_none": ("নেই", "None"),
    "w.rev_owner_only": ("শুধুমাত্র মালিক (Owner) পোস্ট করা ভাউচার বাতিল করতে পারেন।", "Only the owner can reverse a posted voucher."),
    "w.voucher_missing": ("কোন ভাউচারটি বাতিল করতে চান? ভাউচার নম্বরটি লিখে পাঠান (যেমন: STK-000090)।", "Which voucher do you want to reverse? Please send the voucher number (e.g. STK-000090)."),
    "w.voucher_none": ("{v} নম্বরের কোনো ভাউচার খুঁজে পাওয়া যায়নি।", "No voucher found with number {v}."),
    "w.voucher_already_rev": ("{v} ভাউচারটি আগেই বাতিল (রিভার্স) করা হয়েছে।", "Voucher {v} has already been reversed."),
    "w.rev_check": ("এই ভাউচারটি বাতিল করতে চান?", "Reverse this voucher?"),
    "w.b_rev_confirm": ("✅ বাতিল নিশ্চিত", "✅ Confirm Reverse"),
    "w.rev_done": ("✅ {v} ভাউচারটি বাতিল করা হয়েছে। রিভার্সাল ভাউচার: {rv}", "✅ Reversed {v}. Reversal voucher: {rv}"),
}


def t(key: str, lang: str = "bn", **kw) -> str:
    bn, en = T[key]
    s = bn if lang == "bn" else en
    return s.format(**kw) if kw else s


def num(v, places: int | None = None) -> str:
    """South Asian grouping: 676000 -> 6,76,000. Decimals shown only when present."""
    d = Decimal(v or 0).quantize(Decimal("0.01"))
    sign, d = ("-" if d < 0 else ""), abs(d)
    whole, frac = f"{d:.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    while len(head) > 2:
        tail, head = head[-2:] + "," + tail, head[:-2]
    if head:
        tail = head + "," + tail
    return sign + tail + (f".{frac}" if places == 2 or frac != "00" else "")


def taka(v) -> str:
    s = num(v)
    return "-৳" + s[1:] if s.startswith("-") else "৳" + s


class AppError(Exception):
    def __init__(self, code: str, status: int = 422, **params):
        self.code, self.status, self.params = code, status, params
        super().__init__(code)

    def text(self, lang: str) -> str:
        return t("err." + self.code, lang, **self.params)
