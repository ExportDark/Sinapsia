package com.sinapsia.app.data

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class RemoteRepository(private val baseUrl: String, private val apiToken: String = "") : SinapsiaRepository {
    private val quick = OkHttpClient.Builder()
        .addInterceptor { chain ->
            // the optional API_TOKEN of the backend (Ajustes); a request without one is refused with 401
            val request = if (apiToken.isBlank()) chain.request() else chain.request().newBuilder().header("X-Api-Token", apiToken.trim()).build()
            chain.proceed(request)
        }
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS) // a screen should not hang for a minute because the PC went away
        .build()

    // only the model's answer and the upload of a big PDF have reason to wait longer
    private val slow = quick.newBuilder().readTimeout(90, TimeUnit.SECONDS).writeTimeout(60, TimeUnit.SECONDS).build()

    private fun apiOf(client: OkHttpClient): SinapsiaApi = Retrofit.Builder()
        .baseUrl(normalizeBaseUrl(baseUrl))
        .client(client)
        .addConverterFactory(GsonConverterFactory.create(apiGson))
        .build()
        .create(SinapsiaApi::class.java)

    private val api = apiOf(quick)
    private val slowApi = apiOf(slow)

    override suspend fun uploadPdf(fileName: String, bytes: ByteArray, title: String?): Accepted {
        val pdf = "application/pdf".toMediaType()
        val part = MultipartBody.Part.createFormData("file", fileName, bytes.toRequestBody(pdf))
        val titlePart = title?.takeIf { it.isNotBlank() }?.toRequestBody("text/plain".toMediaType())
        return slowApi.uploadPdf(part, titlePart)
    }

    override suspend fun uploadText(title: String?, text: String) = slowApi.uploadText(TextIn(title, text)) // up to 2 MB
    override suspend fun documents() = api.documents()
    override suspend fun document(id: String) = api.document(id)
    override suspend fun retryDocument(id: String) = api.retryDocument(id)
    override suspend fun deleteDocument(id: String) {
        val response = api.deleteDocument(id) // 204 has no body: Retrofit needs Response<Unit> to read it
        if (!response.isSuccessful) throw HttpException(response)
    }
    override suspend fun job(id: String) = api.job(id)
    override suspend fun graph(documentId: String?) = api.graph(documentId)
    override suspend fun node(id: String) = api.node(id)
    override suspend fun impact(nodeId: String, depth: Int, direction: String) = api.impact(nodeId, depth, direction)
    override suspend fun relation(id: String) = api.relation(id)
    override suspend fun setRelationStatus(id: String, status: String) = api.setRelationStatus(id, StatusIn(status))
    override suspend fun reviewRelations(documentId: String, ids: List<String>, status: String, fromStatus: String) =
        api.reviewRelations(documentId, ReviewIn(status, fromStatus, ids)).updated

    override suspend fun ask(question: String, documentId: String?) = slowApi.ask(AskIn(question, documentId))
}

/** Can Retrofit use it? An empty or malformed address makes `baseUrl()` throw, and a saved one would crash every launch. */
fun isValidBaseUrl(raw: String): Boolean = raw.isNotBlank() && normalizeBaseUrl(raw).toHttpUrlOrNull() != null

/** "192.168.1.70:8000" -> "http://192.168.1.70:8000/": Retrofit needs a scheme and a trailing slash. */
fun normalizeBaseUrl(raw: String): String {
    var url = raw.trim()
    if (!url.startsWith("http://") && !url.startsWith("https://")) url = "http://$url"
    return if (url.endsWith("/")) url else "$url/"
}
