from fastapi.responses import Response

def twiml_response(body_text: str):
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Message>{body_text}</Message>
</Response>"""
    return Response(content=xml, media_type="application/xml")
