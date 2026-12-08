from botocore.exceptions import ClientError

from app.clients import aws
from app.core.config import logger, settings

TOKEN_CONFIRMATION_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
</head>
<body style="font-family: Arial, sans-serif; color: #333; background-color: #f9f9f9; margin: 0; padding: 20px;">
    <div style="max-width: 400px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 5px; background-color: #fff;">
        <p>Olá {name},</p>
        <p>Seu código de confirmação é:</p>
        <p style="font-size: 1.5em; color: #d9534f; text-align: center;">{token}</p>
        <p>Por favor, insira este código para completar o processo de verificação.</p>
        <p>Se você não solicitou isso, por favor ignore este e-mail ou entre em contato com nossa equipe de suporte.</p>
        <p style="text-align: center; font-size: 0.9em; color: #666;">Atenciosamente,<br>Nutri Agent</p>
    </div>
</body>
</html>
"""

EMAIL_VERIFICATION_TEMPLATE ="""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
</head>
<body style="font-family: Arial, sans-serif; color: #333; background-color: #f9f9f9; margin: 0; padding: 20px;">
    <div style="max-width: 400px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 5px; background-color: #fff;">
        <p>Olá {name},</p>
        <p>Por favor, verifique seu e-mail clicando no link abaixo:</p>
        <p style="text-align: center;">
            <a href="{verification_link}" style="display: inline-block; padding: 10px 20px; background-color: #d9534f; color: #fff; text-decoration: none; border-radius: 5px;">Verificar E-mail</a>
        </p>
        
        <p>Se o botão acima não funcionar, copie e cole o link abaixo no seu navegador:</p>
        <p style="word-break: break-all; text-align: center;"><a href="{verification_link}" style="color: #d9534f;">{verification_link}</a></p>
        <p>Se você não solicitou esta ação, por favor ignore este e-mail ou entre em contato com nossa equipe de suporte.</p>
        <p style="text-align: center; font-size: 0.9em; color: #666;">
            Atenciosamente,<br>
            Nutri Agent<br>
            <a href="{frontend_url}">{frontend_url}</a>
        </p>
    </div>
</body>
</html>
"""

PASSWORD_RESET_TEMPLATE = """
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
</head>
<body style="font-family: Arial, sans-serif; color: #333; background-color: #f9f9f9; margin: 0; padding: 20px;">
    <div style="max-width: 400px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 5px; background-color: #fff;">
        <p>Olá {name},</p>
        <p>Recebemos uma solicitação para redefinir sua senha.</p>
        <p>Para redefinir sua senha, clique no link abaixo ou copie e cole a URL no seu navegador:</p>
        <p style="text-align: center; margin: 20px 0;">
            <a href="{reset_link}" style="background-color: #d9534f; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Redefinir Senha</a>
        </p>
        <p style="word-break: break-all;">URL: <a href="{reset_link}" style="color: #d9534f;">{reset_link}</a></p>
        <p>Se você não solicitou a redefinição de senha, ignore este e-mail.</p>
        <p style="text-align: center; font-size: 0.9em; color: #666;">Atenciosamente,<br>Nutri Agent</p>
    </div>
</body>
</html>
"""


class MailService:
    @staticmethod
    def send_email(recipient: str, subject: str, body_html: str):
        try:
            response = aws.ses_client.send_email(
                Source=aws.SENDER,
                Destination={
                    "ToAddresses": [recipient],
                    "CcAddresses": [],
                    "BccAddresses": []
                },
                Message={
                    "Body": {
                        "Html": {
                            "Charset": "UTF-8",
                            "Data": body_html
                        }
                    },
                    "Subject": {
                        "Charset": "UTF-8",
                        "Data": subject
                    }
                },
            )
            return response
        except ClientError as e:
            logger.error(f"Error sending email: {e}", e)
            raise e

    @staticmethod
    def send_user_verification_email(recipient: str, name: str, verification_link: str):
        subject = "Nutri Agent - Verificação de E-mail"
        title = "Nutri Agent - Verificação de E-mail"
        body_html = EMAIL_VERIFICATION_TEMPLATE.format(
            title=title,
            name=name,
            verification_link=verification_link,
            frontend_url=settings.FRONTEND_URL,
        )
        logger.debug(f"Sending email verification to {recipient}")
        logger.debug(f"Subject: {subject}")
        # logger.debug(f"Body: {body_html}")
        return MailService.send_email(recipient, subject, body_html)

    @staticmethod
    def send_password_reset_email(recipient: str, name: str, reset_link: str):
        subject = "Nutri Agent - Redefinição de Senha"
        title = "Nutri Agent - Redefinição de Senha"
        body_html = PASSWORD_RESET_TEMPLATE.format(title=title, name=name, reset_link=reset_link)
        logger.debug(f"Sending password reset email to {recipient}")
        logger.debug(f"Subject: {subject}")
        # logger.debug(f"Body: {body_html}")
        return MailService.send_email(recipient, subject, body_html)
