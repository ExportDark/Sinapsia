package com.sinapsia.app.data

import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query

/** Endpoints of docs/API_CONTRACT.md. */
interface SinapsiaApi {
    @Multipart
    @POST("documents")
    suspend fun uploadPdf(@Part file: MultipartBody.Part, @Part("title") title: RequestBody?): Accepted

    @POST("documents/text")
    suspend fun uploadText(@Body body: TextIn): Accepted

    @GET("documents")
    suspend fun documents(): List<DocumentSummary>

    @GET("documents/{id}")
    suspend fun document(@Path("id") id: String): DocumentDetail

    @POST("documents/{id}/retry")
    suspend fun retryDocument(@Path("id") id: String): Accepted

    @DELETE("documents/{id}")
    suspend fun deleteDocument(@Path("id") id: String): Response<Unit>

    @GET("jobs/{id}")
    suspend fun job(@Path("id") id: String): JobOut

    @GET("graph")
    suspend fun graph(@Query("document_id") documentId: String?): GraphOut

    @GET("nodes/{id}")
    suspend fun node(@Path("id") id: String): NodeOut

    @GET("nodes/{id}/impact")
    suspend fun impact(@Path("id") id: String, @Query("depth") depth: Int, @Query("direction") direction: String): ImpactOut

    @GET("relations/{id}")
    suspend fun relation(@Path("id") id: String): RelationOut

    @PATCH("relations/{id}")
    suspend fun setRelationStatus(@Path("id") id: String, @Body body: StatusIn): RelationOut

    @POST("documents/{id}/relations/review")
    suspend fun reviewRelations(@Path("id") id: String, @Body body: ReviewIn): ReviewOut

    @POST("ask")
    suspend fun ask(@Body body: AskIn): AskOut
}
