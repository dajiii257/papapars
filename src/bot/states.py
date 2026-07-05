"""FSM states for bot conversations."""

from aiogram.fsm.state import State, StatesGroup


class BotStates(StatesGroup):
    # Session auth
    waiting_phone = State()
    waiting_code = State()
    waiting_password = State()

    # Parse flow
    waiting_parse_link = State()
    waiting_parse_link_members = State()
    waiting_parse_link_messages = State()

    # Invite flow
    waiting_invite_file = State()
    waiting_invite_link = State()
    waiting_invite_custom_qty = State()
