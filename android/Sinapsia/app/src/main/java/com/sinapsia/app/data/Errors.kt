package com.sinapsia.app.data

import com.google.gson.JsonParser
import retrofit2.HttpException
import java.io.IOException

/** A message in Spanish for the user, never a stack trace. */
fun userMessage(error: Throwable): String = when (error) {
    is HttpException -> backendDetail(error) ?: "El servidor respondió con un error (HTTP ${error.code()})"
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
