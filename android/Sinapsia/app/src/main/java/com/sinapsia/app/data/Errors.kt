package com.sinapsia.app.data

import com.google.gson.JsonParser
import retrofit2.HttpException
import com.google.gson.JsonParseException
import java.io.FileNotFoundException
import java.io.IOException
import java.net.SocketTimeoutException
import javax.net.ssl.SSLException

/** A message in Spanish for the user, never a stack trace. */
fun userMessage(error: Throwable): String = when (error) {
    is HttpException -> backendDetail(error) ?: "El servidor respondió con un error (HTTP ${error.code()})"
    is SocketTimeoutException -> "La PC tardó demasiado en responder. Si está procesando un documento, espera un momento y vuelve a intentar."
    is SSLException -> "La conexión segura falló. El backend usa http://, no https:// (revisa la URL en Ajustes)."
    is JsonParseException -> "La dirección responde, pero no es el backend de Sinapsia (o es de otra versión). Revisa la URL en Ajustes."
    is FileNotFoundException, is SecurityException -> "No se pudo abrir el archivo. Vuelve a elegirlo o compártelo de nuevo."
    is IOException -> "Sin conexión con la PC. Revisa que el backend esté encendido (serve.ps1), que el celular y la PC estén en la misma red (o el celular en el punto de acceso de la PC), el firewall del puerto 8000 y la URL en Ajustes."
    else -> error.message ?: "Ocurrió un error inesperado"
}

/** FastAPI errors come as {"detail": "mensaje"} (422 validation errors as a list: the first message is enough). */
private fun backendDetail(error: HttpException): String? = try {
    val body = error.response()?.errorBody()?.string() ?: return null
    parseDetail(body)
} catch (_: Exception) {
    null
}

fun parseDetail(body: String): String? {
    val detail = JsonParser.parseString(body).asJsonObject.get("detail") ?: return null
    return when {
        detail.isJsonPrimitive -> detail.asString
        detail.isJsonArray && detail.asJsonArray.size() > 0 ->
            detail.asJsonArray[0].asJsonObject.get("msg")?.asString
        else -> null
    }
}
