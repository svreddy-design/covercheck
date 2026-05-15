#!/usr/bin/env python3
"""
Register a SIP outbound trunk with LiveKit.
Run once before making real calls:  python scripts/setup_sip_trunk.py

Requires in .env:
  SIP_PROVIDER_ADDRESS   — SIP termination host (e.g. pstn.twilio.com)
  SIP_AUTH_USERNAME      — account SID (Twilio) or username (Telnyx/others)
  SIP_AUTH_PASSWORD      — auth token / password
  SIP_PHONE_NUMBER       — your outbound caller ID in E.164, e.g. +15551234567

Free-trial options:
  Twilio  → https://console.twilio.com  (address: pstn.twilio.com)
  Telnyx  → https://portal.telnyx.com  (address: sip.telnyx.com)
"""
import asyncio
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from livekit import api as livekit_api

load_dotenv()


async def main():
    address = os.getenv("SIP_PROVIDER_ADDRESS", "")
    username = os.getenv("SIP_AUTH_USERNAME", "")
    password = os.getenv("SIP_AUTH_PASSWORD", "")
    phone = os.getenv("SIP_PHONE_NUMBER", "")

    if not address or not username or not password:
        print(
            "ERROR: Missing SIP credentials in .env\n"
            "  SIP_PROVIDER_ADDRESS=pstn.twilio.com\n"
            "  SIP_AUTH_USERNAME=<account_sid>\n"
            "  SIP_AUTH_PASSWORD=<auth_token>\n"
            "  SIP_PHONE_NUMBER=+15551234567\n"
            "\nGet Twilio free trial at https://console.twilio.com"
        )
        return

    lk = livekit_api.LiveKitAPI(
        url=os.getenv("LIVEKIT_URL", "ws://localhost:7880"),
        api_key=os.getenv("LIVEKIT_API_KEY", "devkey"),
        api_secret=os.getenv("LIVEKIT_API_SECRET", "secret"),
    )

    # Ensure address has a port so livekit-sip skips SRV lookup and uses A record directly.
    # Docker DNS does not support SRV records; pstn.twilio.com has none anyway.
    if ":" not in address:
        address = f"{address}:5060"

    try:
        # Delete any existing trunk with this name so we can re-register with updated address
        existing = await lk.sip.list_outbound_trunk(
            livekit_api.ListSIPOutboundTrunkRequest()
        )
        for trunk in existing.items:
            if trunk.name == "covercheck-outbound":
                print(f"Deleting stale trunk {trunk.sip_trunk_id} ...")
                await lk.sip.delete_trunk(
                    livekit_api.DeleteSIPTrunkRequest(sip_trunk_id=trunk.sip_trunk_id)
                )
                break

        numbers = [phone] if phone else []
        resp = await lk.sip.create_outbound_trunk(
            livekit_api.CreateSIPOutboundTrunkRequest(
                trunk=livekit_api.SIPOutboundTrunkInfo(
                    name="covercheck-outbound",
                    address=address,
                    numbers=numbers,
                    auth_username=username,
                    auth_password=password,
                )
            )
        )
        trunk_id = resp.sip_trunk_id
        print(f"SIP trunk created: {trunk_id}  (address={address})")
        _save_trunk_id(trunk_id)

    finally:
        await lk.aclose()


def _save_trunk_id(trunk_id: str):
    env_path = Path(".env")
    content = env_path.read_text() if env_path.exists() else ""
    if "LIVEKIT_SIP_TRUNK_ID" in content:
        content = re.sub(r"LIVEKIT_SIP_TRUNK_ID=\S*", f"LIVEKIT_SIP_TRUNK_ID={trunk_id}", content)
    else:
        content = content.rstrip("\n") + f"\nLIVEKIT_SIP_TRUNK_ID={trunk_id}\n"
    env_path.write_text(content)
    print(f"Saved LIVEKIT_SIP_TRUNK_ID={trunk_id} to .env")


if __name__ == "__main__":
    asyncio.run(main())
