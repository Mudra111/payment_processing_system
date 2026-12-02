from src.app.modules.payment.schemas import CreatePaymentSchema
from sqlalchemy.orm import Session
from src.app.modules.user.schemas import UserSchema
from src.app.core.exceptions import AppException
from fastapi import status
from src.app.modules.user.models import UserModel
from src.app.modules.wallet.models import WalletModel
from src.app.modules.payment.models import PaymentModel


# create payment
def create_payment(body: CreatePaymentSchema, db: Session, user: UserSchema):

    # Check if Sender_id is same as user id we get from jwt token
    # if body.sender_id != user.id:
    #     raise AppException(
    #         status_code=status.HTTP_400_BAD_REQUEST,
    #         message="Unauthorized to send payment with this sender_id",
    #     )

    # take sender user from jwt token directly
    sender_user = user

    # Check if sender user's wallet exist or not
    sender_wallet = (
        db.query(WalletModel).filter(WalletModel.user_id == sender_user.id).first()
    )

    if not sender_wallet:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Sender user wallet not found",
        )

    # Check if receiver exist or not
    receiver_user = db.query(UserModel).filter(UserModel.id == body.receiver_id).first()

    if not receiver_user:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND, message="Receiver not found"
        )

    # Check if receiver user's wallet exist or not
    receiver_wallet = (
        db.query(WalletModel).filter(WalletModel.user_id == receiver_user.id).first()
    )

    if not receiver_wallet:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Receiver user wallet not found",
        )

    # check if sender user and receiver user has same currency
    if sender_wallet.currency != receiver_wallet.currency:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Currency not matched with receiver",
        )

    # Check if sender user has enough budget for this payment or not
    if sender_wallet.balance < body.amount:
        raise AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Insufficient balance for this transaction",
        )

    # Create payment with status 'PENDING'
    new_payment = PaymentModel(
        sender_id=body.sender_id,
        receiver_id=body.receiver_id,
        amount=body.amount,
        idempotency_key=body.idempotency_key,
        currency=body.currency,
        description=body.description,
        payment_reference=body.payment_reference,
    )

    db.add(new_payment)

    # save database changes
    db.commit()
    db.refresh(new_payment)

    # send processing task to background worker

    return new_payment


# validate payment status
def validate_payment_status(paymnet_id: int, db: Session):
    payment = db.query(PaymentModel).filter(PaymentModel.id == paymnet_id)

    if not payment:
        return False
        # return AppException(
        #     status_code=status.HTTP_404_NOT_FOUND, message="Payment not found"
        # )

    if not payment == "PENDING":
        return False
        # return AppException(
        #     status_code=status.HTTP_406_NOT_ACCEPTABLE,
        #     message="Paymnet Already Processed",
        # )

    return True


def validate_wallets(sender_wallet_id: int, receiver_wallet_id: int, db: Session):
    # check for sender wallet
    sender_wallet = db.query(WalletModel).filter(WalletModel.id == sender_wallet_id)

    if not sender_wallet:
        return AppException(
            status_code=status.HTTP_404_NOT_FOUND, message="Sender Wallet not exists"
        )

    if not sender_wallet.status == "ACTIVE":
        return AppException(
            status_code=status.HTTP_403_FORBIDDEN,
            message="Sender's wallet is not available",
        )

    # check for receiver wallet
    receiver_wallet = db.query(WalletModel).filter(WalletModel.id == receiver_wallet_id)

    if not receiver_wallet:
        return AppException(
            status_code=status.HTTP_404_NOT_FOUND, message="Sender Wallet not exists"
        )

    if not receiver_wallet.status == "ACTIVE":
        return AppException(
            status_code=status.HTTP_403_FORBIDDEN,
            message="Receiver's wallet is not available",
        )

    if sender_wallet_id == receiver_wallet_id:
        return AppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Sender and Receiver are same",
        )

    return True
