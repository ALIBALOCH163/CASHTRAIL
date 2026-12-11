# CashTrail

**Track:** Orders & Operations (with a touch of Growth)
**Built for:** AWSome Build Hackathon 1.0, GIKI
**Team:** [BALOCH] - ALI BALOCH
## Who it is for
Pakistani social-media sellers (Instagram, Facebook, WhatsApp) who sell with cash on delivery (COD) and ship through couriers such as FastEx and SwiftGo.

## The problem
- Couriers hold the seller's cash for days after delivery. Sellers track it from memory or a notebook.
- Some parcels are delivered but never paid for, or are paid short. Sellers rarely notice, because checking a courier statement line by line takes too long.
- Returns and courier fees hide which products actually lose money.
- What sellers told us: [ADD 2 OR 3 SHORT QUOTES FROM SELLERS YOU SPOKE TO. DELETE THIS LINE IF YOU HAVE NONE.]

## What CashTrail does
1. **Money Radar:** one big number showing how much money is sitting with couriers, split by courier.
2. **Return-risk score for new orders:** shows the reasons (no landmark in address, earlier returns, order placed late at night). The seller chooses **Ship it**, **Call first**, or **Ask for advance**. The app never acts on its own.
3. **Courier statement check:** the seller uploads a photo of the courier's statement (handwritten or printed). The app reads it, matches it to orders, and shows missing and short payments in rupees.
4. **Claim draft:** a ready message to the courier in English. Nothing is sent until the seller approves it.
5. **Real profit per product:** after returns and courier fees.

## Responsible design
- A person approves every risky action: sending a claim and shipping a risky order. The app only advises.
- All data in the demo is **made up** and labelled "Fake demo data" in the app. No real person's information is used.
- The statement rows read by AI are shown next to the seller's own orders, so the seller can spot a misread row before approving a claim.

## AWS design
| Part | Service |
|---|---|
| Reads the statement photo (handwritten or printed; Urdu, English or Roman Urdu) | Google Gemini API, called from the Lambda |
| Logic behind the API (calls Gemini, saves results) | AWS Lambda |
| Public endpoint | Amazon API Gateway (HTTP API) |
| Saves statements | Amazon DynamoDB |

Code is in `backend/lambda_function.py`. Setup steps are in `backend/DEPLOY.md`.

**AWS status:** AWS Lambda, API Gateway and DynamoDB are deployed in eu-north-1 (Stockholm). We could not use Amazon Bedrock because our account does not have access to it, so the Lambda reads the photo with the Gemini API instead (model `gemini-3.5-flash-lite`, with automatic fallback to other Gemini models if one is retired). Tested end to end with a made-up printed statement and a made-up handwritten-style statement.

## How to run it
1. Open `index.html` in a browser (works on a phone too).
2. Go to the **Statement** tab and tap **Load fake sample statement**.
3. See the missing and short payments and the claim draft, then tap **Approve and send** (no real message is sent in the demo).
4. To read a real photo: either paste the deployed API URL into `var API_URL=""` near the top of the script, or paste a Gemini API key in the Statement tab.

## Honest notes
- Built during the hackathon with help from an AI assistant (Claude) for code and .
- No code from earlier projects was reused.
- Not built yet: direct courier integrations, a cash-flow calendar, a courier report card.
