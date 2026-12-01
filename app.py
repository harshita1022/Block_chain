import streamlit as st
import hashlib
import json
from pathlib import Path
from datetime import datetime, timedelta

CHAIN_FILE = Path("civicledger_chain.json")

# ---------- BLOCKCHAIN BASICS ----------

def calculate_hash(block):
    """Create a SHA-256 hash from the block's contents."""
    block_text = json.dumps(block, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(block_text.encode("utf-8")).hexdigest()


def create_genesis_block():
    block = {
        "index": 0,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "data": {"action": "Genesis block"},
        "previous_hash": "0"
    }
    block["hash"] = calculate_hash(block)
    return block


def load_chain():
    if not CHAIN_FILE.exists():
        chain = [create_genesis_block()]
        save_chain(chain)
        return chain

    try:
        with open(CHAIN_FILE, "r", encoding="utf-8") as file:
            chain = json.load(file)
        if not chain:
            chain = [create_genesis_block()]
            save_chain(chain)
        return chain
    except (json.JSONDecodeError, OSError):
        st.error("The blockchain file could not be read. Do not overwrite it; check the file.")
        st.stop()


def save_chain(chain):
    with open(CHAIN_FILE, "w", encoding="utf-8") as file:
        json.dump(chain, file, indent=4)


def add_block(chain, event_data):
    previous = chain[-1]
    block = {
        "index": len(chain),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "data": event_data,
        "previous_hash": previous["hash"]
    }
    block["hash"] = calculate_hash(block)
    chain.append(block)
    save_chain(chain)


def verify_chain(chain):
    """Check each block hash and its link to the previous block."""
    for i, block in enumerate(chain):
        saved_hash = block.get("hash")
        block_without_hash = {
            "index": block["index"],
            "timestamp": block["timestamp"],
            "data": block["data"],
            "previous_hash": block["previous_hash"]
        }

        if calculate_hash(block_without_hash) != saved_hash:
            return False, f"Block {i} has been changed."

        if i == 0:
            if block["previous_hash"] != "0":
                return False, "Genesis block link is incorrect."
        elif block["previous_hash"] != chain[i - 1]["hash"]:
            return False, f"Block {i} is not linked to the previous block."

    return True, "All blocks and links are valid."


# ---------- COMPLAINT INFORMATION FROM THE CHAIN ----------

def get_complaints(chain):
    complaints = {}
    for block in chain[1:]:
        event = block["data"]
        complaint_id = event.get("complaint_id")
        if not complaint_id:
            continue

        if complaint_id not in complaints:
            complaints[complaint_id] = {
                "complaint_id": complaint_id,
                "category": event.get("category", ""),
                "location": event.get("location", ""),
                "description": event.get("description", ""),
                "status": "Filed",
                "contractor": "",
                "reopen_count": 0,
                "events": []
            }

        complaint = complaints[complaint_id]
        complaint["events"].append(block)

        action = event.get("action")
        if action == "Assigned":
            complaint["status"] = "Assigned"
            complaint["contractor"] = event.get("contractor", "")
        elif action == "Marked fixed":
            complaint["status"] = "Awaiting citizen confirmation"
        elif action == "Citizen confirmed":
            complaint["status"] = "Closed"
        elif action == "Citizen rejected":
            complaint["status"] = "Reopened"
            complaint["reopen_count"] += 1
        elif action == "Auto-escalated":
            complaint["status"] = "Auto-escalated (still unresolved)"

    return complaints


def auto_escalate(chain):
    """Flag fixed complaints with no citizen response after seven days."""
    complaints = get_complaints(chain)
    now = datetime.now()

    for complaint_id, complaint in complaints.items():
        if complaint["status"] != "Awaiting citizen confirmation":
            continue

        fixed_event = None
        for block in reversed(complaint["events"]):
            if block["data"].get("action") == "Marked fixed":
                fixed_event = block
                break

        if fixed_event:
            fixed_time = datetime.fromisoformat(fixed_event["timestamp"])
            if now - fixed_time >= timedelta(days=7):
                add_block(chain, {
                    "complaint_id": complaint_id,
                    "action": "Auto-escalated",
                    "actor": "System",
                    "note": "No citizen response within 7 days. Complaint remains unresolved."
                })


# ---------- STREAMLIT APPLICATION ----------

st.set_page_config(page_title="CivicLedger", page_icon="🏙️", layout="wide")
st.title("🏙️ CivicLedger")
st.caption("A civic complaint tracker where a complaint closes only after citizen confirmation.")

chain = load_chain()
auto_escalate(chain)
chain = load_chain()
complaints = get_complaints(chain)

st.sidebar.header("Demo user")
role = st.sidebar.selectbox(
    "Choose a role to demonstrate the workflow",
    ["Citizen", "Municipal Department", "Contractor", "Supervisor / Auditor"]
)
st.sidebar.info("This role selector is for an academic demonstration. It is not real login or identity verification.")

# Dashboard
total = len(complaints)
closed = sum(1 for c in complaints.values() if c["status"] == "Closed")
open_count = total - closed
c1, c2, c3 = st.columns(3)
c1.metric("Total complaints", total)
c2.metric("Closed with citizen confirmation", closed)
c3.metric("Not closed", open_count)

st.divider()

# Citizen files a complaint
if role == "Citizen":
    st.subheader("1. File a new complaint")
    with st.form("new_complaint"):
        category = st.selectbox("Complaint category", ["Pothole", "Broken streetlight", "Garbage", "Water leakage", "Other"])
        location = st.text_input("Location / area code", placeholder="Example: Ward 12, Road 4")
        description = st.text_area("Describe the problem")
        submitted = st.form_submit_button("Submit complaint")

    if submitted:
        if not location.strip() or not description.strip():
            st.warning("Please enter both location and description.")
        else:
            existing_ids = list(get_complaints(chain).keys())
            next_number = len(existing_ids) + 1
            complaint_id = f"CL-{next_number:03d}"
            add_block(chain, {
                "complaint_id": complaint_id,
                "action": "Filed",
                "actor": "Citizen",
                "category": category,
                "location": location.strip(),
                "description": description.strip()
            })
            st.success(f"Complaint {complaint_id} has been recorded in the blockchain.")

    st.subheader("2. Confirm or reject completed work")
    pending = [c for c in get_complaints(load_chain()).values()
               if c["status"] in ["Awaiting citizen confirmation", "Auto-escalated (still unresolved)"]]
    if not pending:
        st.info("There are no complaints waiting for your confirmation.")
    else:
        selected_id = st.selectbox("Select complaint", [c["complaint_id"] for c in pending])
        selected = get_complaints(load_chain())[selected_id]
        st.write(f"**Issue:** {selected['category']} — {selected['description']}")
        st.write(f"**Location:** {selected['location']}")
        decision = st.radio("Your response", ["Confirm that it is fixed", "Reject: work is not satisfactory"])
        reason = ""
        if decision.startswith("Reject"):
            reason = st.text_input("Reason for rejection")
        if st.button("Submit response"):
            if decision.startswith("Confirm"):
                action = "Citizen confirmed"
            else:
                action = "Citizen rejected"
                if not reason.strip():
                    st.warning("Please provide a reason for rejection.")
                    st.stop()
            add_block(chain, {
                "complaint_id": selected_id,
                "action": action,
                "actor": "Citizen",
                "reason": reason.strip()
            })
            st.success("Your response has been added to the blockchain.")
            st.rerun()

elif role == "Municipal Department":
    st.subheader("Assign a complaint to a contractor")
    available = [c for c in complaints.values() if c["status"] in ["Filed", "Reopened"]]
    if not available:
        st.info("There are no filed or reopened complaints waiting for assignment.")
    else:
        selected_id = st.selectbox("Select complaint", [c["complaint_id"] for c in available])
        contractor = st.text_input("Contractor / field worker name")
        if st.button("Assign complaint"):
            if contractor.strip():
                add_block(chain, {
                    "complaint_id": selected_id,
                    "action": "Assigned",
                    "actor": "Municipal Department",
                    "contractor": contractor.strip()
                })
                st.success("Complaint assigned and recorded.")
                st.rerun()
            else:
                st.warning("Enter a contractor name.")

elif role == "Contractor":
    st.subheader("Mark assigned work as completed")
    assigned = [c for c in complaints.values() if c["status"] == "Assigned"]
    if not assigned:
        st.info("There are no assigned complaints waiting for work completion.")
    else:
        selected_id = st.selectbox("Select assigned complaint", [c["complaint_id"] for c in assigned])
        st.write(f"**Issue:** {assigned[[c['complaint_id'] for c in assigned].index(selected_id)]['description']}")
        after_photo_note = st.text_input("Optional evidence note (prototype only)", placeholder="Example: repair completed; photo taken")
        if st.button("Mark as fixed"):
            add_block(chain, {
                "complaint_id": selected_id,
                "action": "Marked fixed",
                "actor": "Contractor",
                "evidence_note": after_photo_note.strip()
            })
            st.success("Marked as fixed. It is NOT closed until the citizen confirms.")
            st.rerun()

else:
    st.subheader("Supervisor / Auditor dashboard")
    st.write("Review complaint status, reopening counts and the complete event history.")
    for complaint in complaints.values():
        with st.expander(f"{complaint['complaint_id']} — {complaint['status']}"):
            st.write(f"**Category:** {complaint['category']}")
            st.write(f"**Location:** {complaint['location']}")
            st.write(f"**Description:** {complaint['description']}")
            st.write(f"**Contractor:** {complaint['contractor'] or 'Not assigned'}")
            st.write(f"**Times reopened:** {complaint['reopen_count']}")
            for block in complaint["events"]:
                st.write(f"Block {block['index']} | {block['timestamp']} | {block['data']['action']} | {block['data'].get('actor', '')}")

st.divider()

# All complaints
st.subheader("Complaint register")
if complaints:
    rows = []
    for c in complaints.values():
        rows.append({
            "Complaint ID": c["complaint_id"],
            "Category": c["category"],
            "Location": c["location"],
            "Status": c["status"],
            "Reopened": c["reopen_count"]
        })
    st.dataframe(rows, use_container_width=True, hide_index=True)
else:
    st.info("No complaints have been filed yet.")

# Blockchain explorer / verification
st.subheader("Blockchain verification")
valid, message = verify_chain(chain)
if valid:
    st.success(f"✓ {message}")
else:
    st.error(f"✗ {message}")

st.write(f"**Number of blocks:** {len(chain)}")
with st.expander("View blockchain blocks"):
    for block in chain:
        st.markdown(f"**Block {block['index']}**")
        st.json(block)

st.caption("Educational prototype: data is stored locally in a JSON file. A real deployment would require distributed nodes, secure identity, access controls, privacy safeguards and independent governance.")
